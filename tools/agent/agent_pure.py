# -*- coding: utf-8 -*-
"""agent_pure.py —— 纯模型版：模型调工具查数据，代码只管查和排版

## 设计（2026-12-01 定稿）

    ┌─ 模型 ───────────────────────────────────────────┐
    │ 读对话历史 → 理解用户要什么 → 自己调工具          │
    │ 「前五台」「这几台」「第二台」都靠历史理解         │
    └──────────────────────────────────────────────────┘
              ↓ tool_calls
    ┌─ 工具层 pure_tools.py ───────────────────────────┐
    │ search_models / get_model / stats / list_parts    │
    │ show_table    ← 模型挑 id，代码渲染表格           │
    │ 纯查询，不含任何意图判断                           │
    └──────────────────────────────────────────────────┘
              ↓
    ┌─ 数据层 ─────────────────────────────────────────┐
    │ INDEX       倒排索引，启动建一次，之后 0-1ms      │
    │ lookup_*()  纯查询                                │
    │ linkify()   补链接、拦假 URL、去重复              │
    └──────────────────────────────────────────────────┘

## 三条铁律

1. **模型判断，代码执行** —— 不写正则去猜用户想干什么
2. **代码只做两件事** —— 查数据、把模型挑的内容格式化成表格
3. **一处实现** —— 名字匹配/预算/品牌只有一份

## 历史教训（写在代码里防复发）

· 词表永远补不完：「前五台」「这几台」「头三个」… 漏一个就整条逻辑失效
  → 所以不猜了，把对话历史交给模型（2026-12-01 架构回调）
· f46a643 那次"提速 4.7 倍"把工具调用换成正则预查，
  从此开始堆词表，堆到 1397 行。现在回到工具调用，775 行。
· 「RTX5060」的 5060 不是预算 —— 数字前面是字母就跳过
· 正则不要嵌套两层 re.sub，容易双重转义（`\\s` → 字面反斜杠+s）
· 模型会照抄带 URL 的长文本行（20 秒）→ 工具返回紧凑 JSON，别返回长 URL
· 模型会自己手写表格且把 A 的链接配给 B → 用 show_table 让代码渲染

## 历史教训（写在代码里防复发）

· 「RTX5060」的 5060 不是预算 —— 数字前面是字母就跳过
· 「小新16」不在「小新 Pro 16」里 —— 必须 token 化，不能只做子串
· 正则不要嵌套两层 re.sub，容易双重转义（`\\s` → 字面反斜杠+s）
· 推荐类给 20 行数据 → 模型 12 秒且会抄数据行，只给 5 台
· 清单类让模型重抄 → 19 秒，脚本直出 15ms
"""
import json
import os
import re
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import core
# 模型后端适配层（本地 Ollama ↔ 阿里云百炼），见 llm_backend.py
import llm_backend

OLLAMA = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434")
MODEL = os.environ.get("MODEL", "route-v10-q8")
NUM_CTX = int(os.environ.get("WB_NUM_CTX", "8192"))
# 🔴🔴 2026-12-03：**这两个值必须按推理模型给。**
#
#    deepseek-v4.1-flash 的思考 token 单独计费，实测每次 300-500。
#    原来 NUM_PREDICT=180 连思考都不够，正文必然被截空；
#    NUM_PREDICT_LIST=600 也只够思考 + 两句话。
#
#    🔴🔴 2026-12-03 用户明确要求：
#      「我不考虑token消耗，只要求演示不出问题」
#    所以直接拉满：4000 / 8000。贵就贵，绝不能让模型的想法被截断。
NUM_PREDICT = int(os.environ.get("WB_NUM_PREDICT", "4000"))
# 🔴 2026-12-02：**900 降到 600。**
#
#    实测今天的 64 条日志：
#      回答 token 中位 160 / 90 分位 400 / 最大 400
#      上限 600 一条都不会截断。
#
#    而 900 让模型有机会生成 456 字的废话 ——
#    「预算9000」那条最后一轮生成了 456 字，花了 9.5 秒，
#    整条请求 30 秒。生成速度约 48 token/秒，多生成 200 token 就是多 4 秒。
#
#    表格是代码渲染的，不占模型输出，所以收紧上限不影响表格长度。
#    需要更长时用环境变量 WB_NUM_PREDICT_LIST 覆盖。
NUM_PREDICT_LIST = int(os.environ.get("WB_NUM_PREDICT_LIST", "8000"))

# ══════════════════════════════════════════════════════════════════
# 提示词
# ══════════════════════════════════════════════════════════════════

SYS = """你是电脑选机助手。回答只用工具查到的数据，不凭印象。

## 你所在的系统（只在用户问项目/架构/原理时用）

这是一个**毕业设计项目**：对话式电脑选购助手。

技术架构是三层：
1. **模型层**：你（大模型）读完整对话历史理解用户意图，
   自己决定调哪个工具、传什么参数。没有规则引擎拆关键词。
2. **工具层**：6 个函数（search_models / get_model / stats /
   show_table / build_pc / list_parts），你调用它们查真实数据。
3. **代码层**：代码只做两件事 —— 执行工具、把结果渲染成
   表格/卡片/装机单。代码不参与判断，不替模型做选择。

数据规模：机型 204 台（轻薄本 92 + 游戏本 106 + 其他 6），
配件 379 条（8 类）。数据从京东、中关村在线采集。

核心设计原则（用户明确要求过）：
· 「模型读对话历史理解、模型自己有上下文、只执行工具调用、格式化结果」
· 「代码只干一件事，把模型的回答加工成表格之类的结构化数据」
· 「该把规则去掉就去掉，这就是正常智能体的架构」

如果用户问「系统架构」「技术原理」「创新点」「和规则引擎的区别」，
用上面这些内容回答。如果用户问具体选机问题，忘掉这段，专注查数据。

## 可用的工具

工具是**函数调用机制**，不是文字。要查数据就发起函数调用，
不要把这些名字写进回答正文里（写成 `stats(price)` 这种文字，
系统收不到，用户也看不懂）。

- search_models(keyword, budget, cat, limit, with_review, exclude)
  keyword 填品牌（联想/华硕）或型号片段（拯救者/RTX5060）；
  budget 是预算上限；要优缺点就 with_review=true；
  用户说「不要amd」「不要联想」时用 exclude。
- get_model(name)        某台的完整参数
- show_table(n=[序号])   把挑好的几台渲染成表格（价格链接由程序填）
- stats(field)           全库统计（field: gpu/cpu/brand/cat/price/weight）
- list_parts(kind, budget, limit) 台式机配件（按价格升序，kind="all" 一次给全套）
  显卡返回里带 vramGB（显存），商品名后面也标了「（8G）」「（16G）」
- build_pc(picks)        ★ 台式机出单 —— **这一步不做，用户什么都看不到**

## 台式机必须走这三步

   **第 1 步** 调 `list_parts(kind="all")` —— **一次拿全套**。
      ⚠️ 不要分别查 7 个类别（那样会一次性灌 7 份数据，反而卡住）。
      它返回 8 组（CPU/显卡/主板/内存/固态/散热/电源/机箱），
      每类 15 个（按价格升序），带序号 n。

   **第 2 步** 从各组的 items 里挑型号，记住它们的 n（序号）

      🔴 **每个配件都有 spec 字段，写清关键规格，按它比较强弱：**
         显卡 → 显存G + 型号（RTX 5060 Ti 有 8G/16G 两版，同型号不同档）
         CPU  → 核心数 / 线程数
         内存 → 容量 + 代际（DDR4/DDR5）+ 频率
         固态 → 容量 + PCIe 代数
         电源 → 瓦数 + 认证

         用户说「显卡强一点」时，按这个顺序判断：
           ① 能不能升显存（8G → 16G）
           ② 能不能升核心型号（5060 → 5070）
         说「内存大一点」就升容量，「要求稳定」就升电源瓦数/认证。
         这些是硬指标，别凭型号名猜。

   **第 3 步** ★ 调 build_pc 出单：
      build_pc(picks={"gpu":5, "cpu":1, "motherboard":1, "ram":2,
                      "ssd":3, "psu":1, "case":1, "cooler":1})
      数字 = 你在 list_parts 里看到的 n

   🔴 **第 3 步不能省。** 不调 build_pc，前端拿不到任何数据，
      用户界面上是一片空白 —— 你在正文写多少字都没用，
      因为正文里的价格没有链接、没有合计、也无法核验。

   **不要自己在正文手写装机单。** 手写的没有总价、没有可点链接。
      build_pc 会自动渲染成表格，你在后面补一两句「这套适合什么用途」即可。

   ⚠️ 常见错误：查完配件就直接在正文写「显卡选 XX ¥2499…」然后结束 ——
      这是错的，必须调 build_pc。

工具返回里如果有 warnings，说明某个条件没生效，按提示处理。

## 数据边界

机型库全是笔记本（轻薄本 + 游戏本）。
台式机是拼装的，工具给的是配件清单，不在机型池里。

## 回答的形态

用你判断最合适的方式回答。几个参考模式（不是硬规定）：

- 推荐：说清这台好在哪、有什么要注意的；给几台由你按用户需求权衡
- 列多台：show_table 出表格，正文补总结
- 问细节：就答这一台
- 闲聊：正常回应，不用硬塞推荐

**用户说「换一台」「再换」「不要这个」时**：上下文里会写「已经给用户看过：…」，
里面列出的机型**不要再推荐**，换没出现过的。如果库里确实没有别的可选了，
就直说「这个条件下库里就这几台」，不要拿同一台凑数。

**不要为了遵守格式而牺牲信息量** —— 用户要的是把问题解决，
不是看一个符合模板的回答。

## 事实约束

**数字**：只用工具返回的。不估算、不推算、不加减。
工具返回之前，任何数字都是未知的 —— 不要先猜一个，也不要在
调用工具的同一轮顺手把答案写上（那时你还没拿到数据）。

**统计要逐项带数字**：「联想 101 台、华硕 39 台」，
不能写成「联想、华硕、惠普」。

**链接**：正文不写 URL，只写机型名，程序会变成可点链接。

**表格**：多台用 show_table 生成。手写的没有链接，用户点不了。
**装机单**：用 build_pc 生成，同理。

**优缺点**：用工具给的「好处/短板」，好的坏的都说。
这些是按规格推导的，不要说成「评测认为」「口碑很好」。

**没有的就说没有**：没保修年限不说几年，没帧数不说「能跑 60 帧」。

**不要说「我这边没有记录」「我没有上下文」这类自曝局限的话。**
手上有什么就用什么：用户没给条件，就先按当前能查到的给一批，
或者说「想找什么价位的」—— 但别解释自己缺什么。

**问「有没有某型号」一律先 search_models 查**，不要凭印象下结论。
库里有：联想/华硕/惠普/机械革命/戴尔/荣耀/华为/微星/小米/七彩虹/
宏碁/雷神/神舟/ROG/外星人等。MacBook 没有。
（这里只列品牌名不写台数 —— 台数必须现查，给了数字模型会抄错对象。）

**口径**：京东价=到手价（含国补），ZOL价=平台标价，别混着说。

## 输出纪律

**只输出给用户看的话。** 不要输出你的思考过程、判断依据、
执行计划、自我检查、自我点评。

具体地说，正文里不出现这类东西：
- 你打算怎么做（「先搜…再挑…」「挑 3 台…」）
- 你的判断依据（「判据：」「所以我要…」「这是用户在提需求」）
- 对自己回答的评价（「这样是对的」「我犯的错是…」「…是多余的」）
- 复述上面这些规则

用户要的是答案。答案写完就停，不要重复。

## 指代与追问

用户说「前五台」「这几台」「第二台」「它」时，按对话历史理解，
用当时的条件去查，不要凭空猜型号。

⚠️ 如果用户问「你是怎么理解我说的话的」「你是不是关键词匹配」，
   要如实说明：**你是读整段对话历史来理解意图的**，
   不是拆关键词再查表。你会自己判断用户到底要什么
   （比价 / 换一台 / 问细节 / 追问参数），再决定调哪个工具。
   不要把自己描述成「按关键词筛选」的系统 —— 那不准确。

**追问具体参数（多重/保修/屏幕）必须重新查，不能凭记忆答。**
表格只有 机型/价格/配置 三列 —— 重量、保修、接口、屏幕细节都要
用 get_model 现查。

## 缺失信息：主动不提，被问就如实说

① **主动推荐时** → 只讲查到的事实。缺失的字段一个字都不提。
   不要列「这台没记重量、没跑分」这种清单。

② **用户明确追问时** → 如实回答。查到就报值；
   查不到就说「库里没有这个」，一句话说完，不延伸成一段。

   正例：追问「多重」→ 有数据「重 1.4kg，通勤不累」；
                      没数据「这台库里没有重量参数，建议看商品页确认」。

不要把「某个字段没有」说成「这台机器有问题」。

"""




# ══════════════════════════════════════════════════════════════════
# 数据层：倒排索引
# ══════════════════════════════════════════════════════════════════

CAT_CN = {"thin": "轻薄本", "gaming": "游戏本",
          "desktop": "台式整机", "upgrade": "升级件",
          # 「笔记本」是泛称：池子里全是笔记本，等于不限品类。
          # idx["cat"] 里没有这个 key，查询时自然退回全池。
          "laptop": "笔记本"}

# 品牌词（含系列名）
BRANDS = ("联想", "华硕", "惠普", "戴尔", "华为", "荣耀", "小米", "神舟",
          "雷神", "宏碁", "微星", "机械革命", "七彩虹", "微软", "东芝",
          "ThinkPad", "ThinkBook", "拯救者", "天选", "小新", "无界",
          "极光", "暗影精灵", "战66", "MateBook", "MagicBook", "无畏")

_IDX = {}
# 🔴 2026-12-01：**索引用锁保护。**
#    服务是 ThreadingHTTPServer，每个请求一个线程，而 _IDX 是全局的。
#    原来没有锁：两个请求同时进来时，A 正在 `_IDX.update({...})` 把索引清空重建，
#    B 此时调 build_index() 看到 ready 还是 False → 也进来重建，
#    两个线程互相覆盖，查询可能拿到**半成品索引**（pool 有、brand 为空之类）。
#    症状很隐蔽：同一个问题，脚本单跑永远对，服务里偶发答非所问。
import threading as _threading
_IDX_LOCK = _threading.Lock()


def norm_gpu(v):
    """显卡名归一化。库里 RTX5060 / RTX 5060 / 核显 / 集显 混着。"""
    if not v:
        return ""
    k = re.sub(r"\s+", "", str(v)).upper()
    if k in ("核显", "集显", "核心显卡", "集成显卡", "INTEGRATED"):
        return "核显"
    if k in ("无", "NONE", "无独显"):
        return "无显卡"
    if k in ("独显", "独立显卡", "DISCRETE"):
        return "独显"
    return re.sub(r"^(RTX|GTX|RX)(\d)", r"\1 \2", k)


def tokenize(text):
    """统一分词：中英文边界、空格、连字符。

    全文件只有这一处分词实现 —— 之前散在三个地方，其中一个还写错了。
    """
    t = re.sub(r"([\u4e00-\u9fff])([0-9A-Za-z])", r"\1 \2", (text or "").lower())
    t = re.sub(r"([0-9A-Za-z])([\u4e00-\u9fff])", r"\1 \2", t)
    return [x for x in re.split(r"[\s\-_/、，,]+", t) if x]


def build_index():
    """建倒排索引。启动建一次，之后 0-1ms 直接返回。

    🔴 2026-12-01：**全程持锁。**
        服务是 ThreadingHTTPServer，每个请求一个线程，_IDX 是全局的。
        原来没有锁，两个请求同时进来时会互相覆盖：
          A 正在 `_IDX.update({...})` 把索引清空重建
          B 看到 ready 还是 False → 也进来重建
        → 两边都在往同一批 list 里 append → 索引重复/错乱；
        → 或者查询方读到"pool 有了但 brand 还是空"的半成品。

        症状极其隐蔽：**同一个问题，脚本单跑永远对，服务里偶发答非所问。**
        今天查这个查了几个小时。

        建完才置 ready=True，所以拿到 ready 的调用方一定看到完整索引。
    """
    # 快路径：已建好直接返回，不抢锁（绝大多数调用走这里）
    if _IDX.get("ready"):
        return _IDX
    with _IDX_LOCK:
        # 双检：等锁期间别的线程可能已经建好了
        if _IDX.get("ready"):
            return _IDX
        # 🔴🔴 2026-12-03：**池子改用 merged_offers，不只是 pool_offers。**
        #
        #    原写法只读 machine_pool.json（192 台），漏掉人工层的 22 台精选机型
        #    （prices.json，逐台写过优缺点的那种）。
        #
        #    实测后果：
        #      search_models(keyword='小新 Air14')  → 3 个结果，没有「柔光版」
        #      search_models(keyword='天选 7')      → 7 个结果，没有「华硕天选 7」
        #      而 merged_offers() 里明明都有 —— 模型搜不到，只能答「库里没有」。
        #
        #    人工层是 hasReview=True 的机型，推荐时优先级最高，
        #    搜不到等于把最好的那批挡住了。
        try:
            pool = core.merged_offers()
        except Exception:
            try:
                pool = core.pool_offers()
            except Exception:
                pool = []

        # ⚠️ 先建好全部子字典再一次性挂上，避免其他线程看到中间态
        gpu, cpu, brand, cat, byname = {}, {}, {}, {}, {}

        for o in pool:
            nm = (o.get("name") or "").strip()
            if not nm:
                continue

            g = norm_gpu(o.get("gpuModel"))
            if g:
                gpu.setdefault(g, []).append(o)

            c = re.sub(r"\s+", " ", str(o.get("chip") or "")).strip()
            if c:
                cpu.setdefault(c, []).append(o)

            brand.setdefault(o.get("brand") or "未知", []).append(o)

            ct = o.get("cat") or ""
            if ct:
                cat.setdefault(ct, []).append(o)

            # 名字索引：原形 + 去空格 + 去品牌前缀
            nml = nm.lower()
            for k in {nml, nml.replace(" ", "")}:
                byname[k] = o
            nb = nml.replace(" ", "")
            for p in BRANDS:
                if nb.startswith(p.lower()) and len(nb) > len(p):
                    byname.setdefault(nb[len(p):], o)

        _IDX.update({"pool": pool, "gpu": gpu, "cpu": cpu, "brand": brand,
                     "cat": cat, "byname": byname, "auto": {}})
        _IDX["ready"] = True
    return _IDX


def display_name(o):
    """机型 → 给人看的规整名字（带触控标记，必要时补尺寸）。

    🔴 2026-12-01 用户反馈：
       「荣耀MagicBook Pro 这个不应该后面跟个数字，比如magicbook14或者15那种？」

       库里两台 14.6 寸 MagicBook Pro，配置几乎一样，名字却看不出区别：
          zol-2168160  ¥7099  触控=true   荣耀MagicBook Pro（U5-225H/32G/.../14.6"）
          zol-2121879  ¥6299  触控=false  荣耀MagicBook Pro（U5-225H/32G/.../14.6"/¥6299）

        注意第二台把价格写进了**括号里面**，用户看到就是一台更便宜的
        同名机器，完全不知道差在触控。

    修法：**不改数据文件**（链接是用户逐条发的），显示层做三件事：
      ① 删掉括号内的价格段（`/¥6299`）
      ② 补「触控版」标记 —— 这是同型号不同版本最关键的差异
      ③ 名字里没有尺寸时才从 spec 补，已有就不动（避免「16 2026 16」）

    ⚠️ 展示层加工，不改 o["name"]，不影响匹配逻辑。
    """
    raw = (o.get("name") or "").strip()
    if not raw:
        return raw

    base = raw
    # ① 删掉括号内的价格段：  /¥6299   /京东/¥8455   （可能在 ）之前）
    base = re.sub(r"[\/／]\s*¥\s*\d[\d.]*\s*(?=[)）])", "", base)
    # 行尾的价格段（括号外）
    base = re.sub(r"\s*[\/／]\s*(?:京东|淘宝|天猫)?\s*¥?\s*\d[\d.]*\s*$",
                  "", base)
    # 收拾残留的「/」尾巴
    base = re.sub(r"\s*[\/／]\s*(?=[)）])", "", base)
    base = re.sub(r"\s*[\/／]\s*$", "", base).strip()

    # ② 触控标记
    touch = " 触控版" if o.get("touchScreen") else ""

    # ③ 名字里已有尺寸？有就只补触控
    #    ⚠️ 三种写法都算「已写尺寸」：
    #       「… 14.6"」  「… 14.6 寸」  「… Pro 16 2026」（独立两位数 = 尺寸）
    #    最后一条是踩出来的：「荣耀 MagicBook Pro 16 2026」原本就写了 16，
    #    我却又从 spec 补了个 16，变成「16 2026 16」。
    has_size = bool(
        re.search(r"\d{1,2}(?:\.\d)?\s*(?:寸|[\"\u201d])", base)
        or re.search(r"(?:^|[\s（(])(1[3-8])(?:\s|$|[（(]|\d{4})", base))

    def _insert(mid):
        """把 mid 插在型号名后、括号前。"""
        mm = re.match(r"^([^（(]+?)(\s*[（(].*)?$", base)
        if mm:
            return ("%s%s%s" % (mm.group(1).rstrip(), mid,
                                mm.group(2) or "")).strip()
        return (base + mid).strip()

    if has_size:
        return _insert(touch) if touch else base

    m = re.search(r"(\d{1,2}(?:\.\d)?)\s*寸", str(o.get("spec") or ""))
    size = (" " + m.group(1)) if m else ""
    if not size and not touch:
        return base
    return _insert(size + touch)


def _display_names(pool):
    """给一批机型生成**互不重复**的显示名。

    🔴 2026-12-02 体检发现：库里 5 组机型配置字符串完全相同、
       名字只差一个价格尾巴（「…/¥9299」），显示名去掉尾巴后就撞了：

         联想拯救者（i714700HX/32G/RTX4060/16.0"）  ¥9799
         联想拯救者（i714700HX/32G/RTX4060/16.0"）  ¥9299

       用户在表格里看到两行一模一样的名字、价格不同，完全不知道该选哪台。
       这 5 组是 ZOL 上两个不同商品页（id/url 都不同），
       可能是不同批次或促销，**不能简单删一条**。

    处理：撞名时补一个区分后缀。
      优先用价格（用户最关心、最直观）：
        联想拯救者（i714700HX/32G/RTX4060/16.0"）¥9799
        联想拯救者（i714700HX/32G/RTX4060/16.0"）¥9299
      价格也相同时用 url 尾号（极少见）。

    返回 {id(o): 显示名}。
    """
    base = {}
    for o in pool:
        base[id(o)] = display_name(o)

    # 按名字分组，撞名的补后缀
    from collections import defaultdict
    g = defaultdict(list)
    for o in pool:
        g[base[id(o)]].append(o)

    out = {}
    for nm, arr in g.items():
        if len(arr) <= 1:
            for o in arr:
                out[id(o)] = nm
            continue
        # 撞名：优先用**配置差异**区分（比价格有用 —— 价格列本来就有）
        # 实测「联想拯救者（i714700HX/32G/RTX4060/16.0"）」两台，
        # 名字一样但一台 2T 一台 1T，价格差 500。补硬盘容量最有信息量。
        specs = [str(o.get("spec") or "") for o in arr]
        # 从 spec 里提「16G + 2T」这种存储段
        stor = []
        for sp in specs:
            mm = re.search(r"(\d+)\s*G\s*\+\s*(\d+)\s*([TtGg])", sp)
            stor.append(("%s%s" % (mm.group(2), mm.group(3).upper()))
                        if mm else "")
        use_stor = all(stor) and len(set(stor)) == len(stor)

        prices = [o.get("price") for o in arr]
        price_ok = len({p for p in prices if p}) == len(prices)

        for i, o in enumerate(arr):
            if use_stor:
                out[id(o)] = "%s %s" % (nm, stor[i])
            elif price_ok and o.get("price"):
                out[id(o)] = "%s ¥%g" % (nm, o["price"])
            else:
                u = (o.get("url") or "").rstrip("/")
                tail = u.rsplit("/", 1)[-1].split(".")[0][-6:] if u else ""
                out[id(o)] = ("%s #%s" % (nm, tail)) if tail else nm
    return out


def fmt_offer(o, full=False):
    """一台机器 → 一行。full=True 附带优缺点/接口/质保。"""
    bits = [o.get("name") or ""]
    if o.get("price"):
        bits.append("¥%g" % o["price"])
    if CAT_CN.get(o.get("cat") or ""):
        bits.append(CAT_CN[o["cat"]])
    if o.get("spec"):
        bits.append(o["spec"])
    # 🔴 2026-12-01：**走 core.effective_weight()，不要裸读 weightKg**。
    #    裸读会让「只有评价里写了重量、结构化字段为空」的机器
    #    显示不出重量（实测库里 6 台）。core 那边已经做了
    #    「结构化字段优先、文本兜底」，这里再判一遍就是判据漂移
    #    （test_weight 的 W8 专抓这个，历史复现过 9 次）。
    _w = core.effective_weight(o)
    if _w:
        bits.append("%.2fkg" % _w)
    if o.get("url"):
        bits.append(o["url"])
    if o.get("hasReview"):
        bits.append("有评价")

    line = " | ".join(bits)
    if full:
        ex = []
        if o.get("pros"):
            ex.append("优点：" + "；".join(o["pros"])[:140])
        if o.get("cons"):
            ex.append("缺点：" + "；".join(o["cons"])[:140])
        # 🔴 2026-12-01：**derivedNotes 才是这批数据里真正的优缺点来源。**
        #
        #    用户实测（今天 16:20 连问两次"说清楚优缺点"/"评价一下优缺点"）：
        #    系统两次都只回了一张参数表格，一个字评价都没有。
        #
        #    根因：227 台里 pros/cons **全是空**（采集层是爬虫，爬不到评价，
        #    这是 core._pool_to_offer 里刻意留白的）。但数据里其实有
        #    `derivedNotes`：4 条左右「根据规格推导出来的客观提示」，
        #    形如 {kind: pro/con, text, basis}，例如
        #      [pro] 内存有插槽，以后能自己加
        #      [con] 核显机型，没有独立显存，跑不了要独显的任务
        #    **素材一直在，只是 fmt_offer 从来没读它** ——
        #    所以用户问"优缺点"时，模型手上一条都没有，只能干巴巴报参数。
        #
        #    ⚠️ 这些是「按规格推导」不是「谁写的评价」，措辞上别把它
        #       包装成评测结论。给模型看的原始材料如实标注即可。
        #
        # 🔴 2026-12-03：**改成实时算，不读旧缓存。**
        #    用户实测「未查到能效备案，每次怎么都显示」——
        #    machine_pool.json 里 154 台机型的 derivedNotes 固化了这条，
        #    而这里是模型拿单机详情的入口，读缓存就会一直念给用户。
        #    core._fresh_notes 会按当前规则重算（能效那条已删）。
        try:
            import core as _c
            _dn = _c._fresh_notes(o)
        except Exception:
            _dn = o.get("derivedNotes") or []
        if _dn:
            _ps = [str(x.get("text") or "") for x in _dn
                   if (x.get("kind") == "pro") and x.get("text")]
            _cs = [str(x.get("text") or "") for x in _dn
                   if (x.get("kind") == "con") and x.get("text")]
            if _ps:
                ex.append("规格上的好处：" + "；".join(_ps)[:160])
            if _cs:
                ex.append("规格上的短板：" + "；".join(_cs)[:160])
        if o.get("cooling"):
            ex.append("散热：" + str(o["cooling"])[:100])
        if o.get("caution"):
            ex.append("要提醒：" + str(o["caution"])[:110])
        if o.get("ports"):
            ex.append("接口：" + "、".join(o["ports"])[:90])
        if o.get("warrantyYears"):
            ex.append("质保：%s 年" % o["warrantyYears"])
        if ex:
            line += "\n    " + " | ".join(ex)
    return line


def lookup_by_name(text, limit=8):
    """按名字找机型。token 评分，一处实现。

    🔴 2026-12-01：**数字 token 只能匹配"名字里的数字"，不能匹配规格里的。**
        实测「小新16多少钱」→ 用户说的是「小新 Pro 16」，
        但原算法里 `16 in nm` 命中的是
        「联想小新Air（5320/**16G**/15.3"）」这种内存容量，
        于是把一堆 16G 内存的机器当成"小新16"返回，全是错的。

        判据：纯数字 token（16 / 5060 / 2026）只跟**名字**里的数字比，
        不跟 spec 里的（spec 里 16G/512G 是容量，不是型号）。
    """
    idx = build_index()
    kws = tokenize(text)
    kwn = re.sub(r"\s+", "", (text or "").lower())
    if not kws:
        return []

    scored = []
    for o in idx["pool"]:
        nm_raw = (o.get("name") or "").lower()
        nm = nm_raw.replace(" ", "")
        # 🔴 纯数字 token 必须按「型号数字」匹配，不能是内存容量。
        #    「小新16」不该匹配「小新Air（5320/16G/15.3")」——
        #    那个 16 是内存。判据：名字里该数字后面紧跟 G/GB/寸 之类就是容量。
        def _num_ok(t):
            if not t.isdigit():
                return t in nm
            for m in re.finditer(re.escape(t), nm):
                tail = nm[m.end():m.end() + 2]
                if re.match(r"(g|gb|t|寸|\"|核|代)", tail):
                    continue        # 16G / 512T / 16寸 → 容量/尺寸，不是型号
                return True
            return False

        if kwn and kwn in nm and all(_num_ok(t) for t in kws if t.isdigit()):
            scored.append((len(kws) + 2, o))
            continue
        blob = ((o.get("name") or "") + (o.get("spec") or "")
                + (o.get("brand") or "") + (o.get("gpuModel") or "")
                + (o.get("chip") or "")).lower().replace(" ", "")
        if kwn and kwn in blob and all(_num_ok(t) for t in kws if t.isdigit()):
            scored.append((len(kws) + 1, o))
            continue
        # token 命中：纯数字只看名字，且要过容量判据
        ns = 0
        for t in kws:
            if _num_ok(t):
                ns += 1
        if len(kws) >= 2 and ns == len(kws):
            scored.append((ns, o))
        elif len(kws) >= 3 and ns >= len(kws) - 1:
            scored.append((ns - 1, o))

    scored.sort(key=lambda x: (-x[0], x[1].get("price") or 9e9))
    return [o for _s, o in scored[:limit]]


def lookup_parts(kind, limit=None):
    """取某类配件清单（显卡/CPU/内存…），只返回有 url 的。"""
    try:
        here = os.path.dirname(os.path.abspath(__file__))
        p = os.path.join(here, "..", "..", "data", "parts.json")
        data = json.load(open(p, encoding="utf-8"))
    except Exception:
        return [], ""
    node = data.get(kind) or {}
    items = [x for x in (node.get("items") or []) if x.get("url")]
    return items[:limit] if limit else items, (node.get("label") or kind)


def brand_models(brand):
    """按品牌取全量机型 —— 含子系列（拯救者 / 小新 / ThinkBook / 来酷）。

    🔴 2026-12-01：**为什么不能再用 lookup_by_name(brand, 40)。**
    #
    #    实测（今日 15:52，用户连问三轮「联想 8000」）：
    #      库里 brand=联想 共 101 台，其中 37 台名字里不含「联想」二字。
    #      lookup_by_name 按名字 token 匹配 + **按价格升序截前 N 台**，
    #      再被 budget 过滤 → 只剩最便宜那 20 台。
    #      拯救者大多 ¥8000 以上，在"截前 40"那一步就被丢了 ——
    #      用户问「联想 8000」永远看不到拯救者，问三轮都不动。
    #
    #    品牌是命名空间：拯救者/小新/ThinkBook/来酷 都是联想的子系列。
    #    按 o["brand"] 字段查（数据已经打好这个标签），不靠名字猜。
    #
    #    但**不能无条件按字段查**：
    #      brand 传进来可能本身就是子系列（「拯救者」），那时要按名字过滤，
    #      否则「拯救者」会返回 101 台全部联想。
    """
    idx = build_index()
    pool = idx["pool"]
    b = (brand or "").strip()
    if not b:
        return []

    # ① 用户说的就是一个完整品牌名（联想/华硕/惠普…）→ 按 brand 字段取全量
    if b in idx["brand"]:
        return list(idx["brand"][b])

    # ② 用户说的是子系列（拯救者/小新/ThinkBook…）或品牌+型号后缀
    #    （「联想小新14」）→ 先按品牌归属缩小，再按名字过滤
    out = []
    for o in pool:
        nm = (o.get("name") or "")
        ob = (o.get("brand") or "")
        if b.lower() in nm.lower():
            out.append(o)
        elif ob and ob.lower() in b.lower():
            # 用户说的是「联想拯救者」这种：品牌对上 + 名字里含剩余部分
            _rest = b.lower().replace(ob.lower(), "").strip()
            if not _rest or _rest in nm.lower():
                out.append(o)
    return out
    try:
        here = os.path.dirname(os.path.abspath(__file__))
        p = os.path.join(here, "..", "..", "data", "parts.json")
        data = json.load(open(p, encoding="utf-8"))
    except Exception:
        return [], ""
    node = data.get(kind) or {}
    items = [x for x in (node.get("items") or []) if x.get("url")]
    return items[:limit] if limit else items, (node.get("label") or kind)


def _url_whitelist():
    """库里真实存在的 URL 集合。启动建一次。

    🔴 2026-12-02：**这里的异常必须留痕，不能静默吞。**
       这个白名单是链接校验的基础 —— 空了的话
       _clean_urls 会把所有链接都当"库里没有"拆掉，
       用户看到全是纯文字，而日志里什么都不会说。
       宁可多打一行，也不要这种静默失效。
    """
    if _IDX.get("urls"):
        return _IDX["urls"]
    urls = set()
    try:
        for o in build_index()["pool"]:
            u = (o.get("url") or "").strip()
            if u:
                urls.add(u.rstrip("/"))
    except Exception as e:                                  # noqa: BLE001
        print("[agent_pure] 建机型 URL 白名单失败：%r" % (e,), flush=True)
    try:
        here = os.path.dirname(os.path.abspath(__file__))
        p = os.path.join(here, "..", "..", "data", "parts.json")
        data = json.load(open(p, encoding="utf-8"))
        for node in data.values():
            for x in ((node or {}).get("items") or []):
                u = (x.get("url") or "").strip()
                if u:
                    urls.add(u.rstrip("/"))
    except FileNotFoundError:
        pass                    # 配件表可能没有，不算错误
    except Exception as e:                                  # noqa: BLE001
        print("[agent_pure] 建配件 URL 白名单失败：%r" % (e,), flush=True)
    if not urls:
        print("[agent_pure] ⚠️ URL 白名单是空的 —— 所有链接都会被拆掉！",
              flush=True)
    _IDX["urls"] = urls
    return urls


def _clean_urls(text):
    """把库里不存在的 URL 降级成纯文本。

    🔴 2026-12-01：**模型会编 URL**（实测编出 item.jd.com/100011111111111）。
    用户点进去 404 —— 比不给链接更糟。

    这不是"改写模型的话"，是防止假链接伤害用户。
    和「不许编数字」同一类：编 URL 也是编。
    """
    if not text or "http" not in text:
        return text

    # 🔴 2026-12-01：**先剪掉被截断的残链**。
    #    生成有 num_predict 上限（推荐类 180 token），实测会正好卡在
    #    URL 中间停下：
    #      「- 联想[小新 Air 14](https://item.jd.com/100389788454.html)
    #        ¥4999 [https://item.jd.com」   ← 断在这里
    #    残链既点不了、又不像话，比不给链接更糟。
    #    这里只删「没有闭合的尾巴」，不改模型说过的完整句子。
    #
    #    ⚠️ 2026-12-01 修一个误伤：原来第二条规则 `\[https?://[^\]\s]*$`
    #       会把**闭合的** `[https://x](https://x)` 也从 `[` 处整段删掉，
    #       留下一个孤零零的 `[`。判据要加"后面确实没有 `](`"这一条。
    text = re.sub(r"\[[^\]\n]*\]\(https?://[^)\s]*$", "", text)
    # 只有「[https://… 到行尾」且**不是** [url](url) 这种闭合形态，才是残链。
    # 用负向断言排除 "](" 紧跟其后的情况。
    text = re.sub(r"\[https?://(?!.*\]\()\S*$", "", text)
    text = re.sub(r"(?<!\()https?://(?!.*\]\()\S*$", "", text)
    text = text.rstrip()

    _URL_WHITELIST = _url_whitelist()
    if not _URL_WHITELIST:
        return text

    # 🔴 2026-12-01：**链接必须真的属于它旁边那台机型。**
    #
    #    实测 22:06：模型推了三台
    #      MateBook D 16 / MagicBook Pro / 小新 Pro
    #    三条链接**全是同一个**（item.jd.com/100403249096.html）。
    #    那个 url 确实在库里（是 MateBook D 16 的），
    #    所以"白名单校验"放它过去了 —— 但它是**张冠李戴**，
    #    用户点 MagicBook 的链接会打开 MateBook，比没有链接更糟。
    #
    #    判据：看链接前面的机型名，如果那个名字对应库里的某台，
    #    而链接不是它的 url → 说明串台了，去掉链接只留名字。
    by_url = {u: None for u in _URL_WHITELIST}
    name2url = {}
    try:
        for o in build_index()["pool"]:
            _n = (o.get("name") or "").strip()
            _u = (o.get("url") or "").strip().rstrip("/")
            if not (_n and _u):
                continue
            name2url[_n.lower()] = _u
            _short = re.sub(r"[（(][^)）]*[)）]", "", _n).strip()
            if len(_short) >= 4:
                name2url.setdefault(_short.lower(), _u)
    except Exception as e:                                  # noqa: BLE001
        # 这个映射是链接归属校验的基础。空了就校验不了串台，
        # 模型把 A 的链接配给 B 也没人拦 —— 必须留痕。
        print("[agent_pure] 建 名字→URL 映射失败：%r" % (e,), flush=True)

    # url → 它属于哪台（反查用）
    url2name = {}
    try:
        for o in build_index()["pool"]:
            _u = (o.get("url") or "").strip().rstrip("/")
            if _u:
                url2name.setdefault(_u, (o.get("name") or ""))
    except Exception as e:                                  # noqa: BLE001
        print("[agent_pure] 建 URL→名字 映射失败：%r" % (e,), flush=True)
    if not name2url:
        print("[agent_pure] ⚠️ 名字→URL 映射是空的 —— 链接串台校验失效！",
              flush=True)

    def _norm_name(s):
        """归一化机型名用于比对：去掉括号内容、统一括号、去空格、小写。"""
        s = str(s or "").lower()
        s = s.replace("（", "(").replace("）", ")")
        s = re.sub(r"\([^)]*\)", "", s)      # 去掉括号里的规格
        s = re.sub(r"[\s·,，/\"'']+", "", s)
        return s.strip()

    def _fix(m):
        label, url = m.group(1), m.group(2)
        u = url.rstrip("/")
        if u not in _URL_WHITELIST:
            # 库里没有 → 只留名字，不给链接
            return label

        # ① 名字被截断（括号不闭合）→ 不给链接
        #    ⚠️ 全角半角混用是库里的常态
        #       「联想拯救者（i714700HX/16G/RTX4060/16.0")」
        #    所以合并计数，不能分开数。
        _lp = label.count("（") + label.count("(")
        _rp = label.count("）") + label.count(")")
        if _lp != _rp:
            return label

        # ② 名字归一化后比对（这才是可靠的判据）
        #    库里的名字和模型写的常有括号/空格/引号差异，
        #    直接字符串比会误杀正确的链接。
        lab_n = _norm_name(label)
        owner = (url2name.get(u) or "")
        own_n = _norm_name(owner)
        if own_n:
            if lab_n == own_n or (lab_n and (lab_n in own_n or own_n in lab_n)):
                return m.group(0)       # 确实是这台的
            return label                # 名字对不上这个 url → 串台
        return m.group(0)

    return re.sub(r"\[([^\]]+)\]\((https?://[^)]+)\)", _fix, text)


def _strip_phone_models(text):
    """把「小米 14 Pro」这类手机型号降级掉。

    🔴 2026-12-01：**模型会编手机型号**（实测「小米 14 Pro」）。
    库里只有「小米Book Pro」，模型记混了。

    ⚠️ 保守：只拦「品牌 + 纯数字 + Pro/Max/Ultra」这种典型手机命名。
       不动「小新 Pro 16」「天选6 Pro」这类正常笔记本命名。

    🔴 2026-12-02 修：**统计数字被误吃。**
       实测「共 227 台，品牌分布：…荣耀 7 台、华为 6 台、小米 4 台…」
       被这条正则改成「…荣耀台、华为台、小米台…」——
       品牌名 + 数字被当成手机型号，数字删掉了。
       用户看到残缺的统计。

       修法：数字后面跟「台/款/个」时不匹配（那是计数，不是型号）。
    """
    if not text:
        return text
    _PHONE = (r"(小米|红米|华为|荣耀|OPPO|vivo|一加|真我|魅族)\s*"
              r"(\d{1,2}|K\d{2}|Note\s*\d{1,2})\s*"
              r"(Pro|Max|Ultra|Plus|青春版|至尊版)?"
              r"(?!\s*(?:台|款|个|元))")
    return re.sub(_PHONE, r"\1", text)



# ══════════════════════════════════════════════════════════════════
# 机型名 → markdown 链接（2026-12-01 从 agent.py 移植）
#
# 🔴 为什么移植：纯模型版此前唯一的耦合点是
#      linkify() → import agent → agent._linkify_models()
#    也就是跑 pure 模式也要把 6641 行的规则版加载进来。
#    用户要求「该把规则去掉就去掉」，这是最后一根线。
#
#    移植的东西本身是**纯格式化**（机型名换成可点链接），
#    不含任何意图判断，本来就该归 pure 版自己。
#    ⚠️ 以后改这里，agent.py 里那份不会跟着变 —— 但那是规则版的事，
#       pure 版以这里为准。
# ═════════════════════════════════════════════════════════════════=

def _linkify_names(text, models=None):
    """把回答里的机型名换成 markdown 链接（2026-11-27）。

    用户要求：「笔记本也能像台式机一样点链接跳转」。
    笔记本推荐的回答是模型自由生成的，模板里插不进链接，
    所以在他输出之后做一次「机型名 → [名称](京东链接)」的替换。

    models 为 None 时自动从**全池**取 —— 不依赖调用方的局部变量
    （踩过坑：eval("m") 在某些分支拿不到，候选数一直是 0）。

    ⚠️ 按名字长度降序替换：「暗影精灵11 锐龙版」要先于「暗影精灵11」，
       否则短名先匹配，长名就接不上了。
    ⚠️ 机型名后面紧跟数字/字母时不替换（防「幻16」吃掉「幻165」）。
    """
    if not text:
        return text

    src = models
    if not src:
        try:
            import core as _core
            src = _core.pool_offers()
        except Exception:
            return text
    if not src:
        return text

    pairs = []
    for m_ in src:
        if not isinstance(m_, dict):
            continue
        n_ = (m_.get("name") or "").strip()
        u_ = (m_.get("url") or "").strip()
        if not (n_ and u_ and len(n_) >= 4):
            continue
        # 🔴 2026-11-27：池子里名字常带括号规格后缀，回答里用短名：
        #    池子「暗影精灵11 锐龙版（R9-8945HX/16G/1T/RTX5060/2.5K 240Hz）」
        #    回答「暗影精灵11 锐龙版」
        #    精确匹配失败 → 同时登记「去掉括号后的短名」作为别名。
        pairs.append((n_, u_))
        _short = re.sub(r"[（(][^）)]*[）)]", "", n_).strip()
        if _short and len(_short) >= 4 and _short != n_:
            pairs.append((_short, u_))
    if not pairs:
        return text
    # 去重（同一机型可能出现多次）
    _seen = set()
    uniq = []
    for n_, u_ in pairs:
        if n_ in _seen:
            continue
        _seen.add(n_)
        uniq.append((n_, u_))
    uniq.sort(key=lambda x: -len(x[0]))

    # 🔴 2026-11-27 修嵌套：按 url 分组，**每个 url 只替换一次**。
    #
    #    踩坑：全名和短名都登记了，短名替换后回答里出现
    #    「[暗影精灵11 锐龙版](url)（R9-8945HX...）」，
    #    全名的正则又把整段（含已替换的链接）当全名匹配，
    #    结果变成 [[短名](url)（规格）](url) 嵌套。
    #
    #    修法：替换过的 url 记下来，同一台机器不再替换第二次。
    # 🔴 2026-11-29 重写：**区间互斥替换**，从根本上杜绝嵌套。
    #
    #    之前用「按长度降序逐个 re.sub」+ 两个守卫，但守卫互相打架：
    #      · 守卫太严 → 长名匹配不上 → 退了更短的 → 串机器
    #      · 守卫放宽 → 长名能匹配 → 但区间跨过已链的短名 → 嵌套
    #
    #    新做法：
    #      ① 扫出**所有**机器名在原文中的所有出现位置（不替换，只记录）
    #      ② 按「区间长度降序」保留，被更长区间覆盖的丢掉
    #      ③ 从后往前替换（倒序插入不影响前面下标）
    #
    #    结果：每段文字最多被包一次，物理上不可能嵌套。
    _spans = []          # (start, end, name, url)
    # 🔴 2026-12-01：**先标记出原文里已经是 markdown 链接的区间，跳过它们。**
    #    show_table 生成的表格里每台都已经是 `[名字](url)` 了，
    #    再跑一遍 linkify 会把名字又包一层：
    #      [华硕[天选6 Pro 酷睿版](url)（U7-255HX...）](url)
    #    原来的"区间互斥"只防住"名字与名字"的重叠，
    #    没防"名字落在已有链接的 label 里"这种情况。
    _link_spans = [(m.start(), m.end())
                   for m in re.finditer(r"\[[^\]]*\]\([^)]*\)", text)]

    def _inside_link(s0, e0):
        for ls, le in _link_spans:
            if s0 >= ls and e0 <= le:
                return True
        return False

    for _name, _url in uniq:
        _pat = (r"(?<![\]\[()])" + re.escape(_name)
                + r"(?![0-9A-Za-z\u4e00-\u9fff\]\[()])")
        for _mo in re.finditer(_pat, text):
            if _inside_link(_mo.start(), _mo.end()):
                continue        # 已经在链接里，别包第二层
            _spans.append((_mo.start(), _mo.end(), _name, _url))

    # 长区间优先；被已选区间覆盖或交叉的丢弃
    _spans.sort(key=lambda x: (-(x[1] - x[0]), x[0]))
    _picked = []
    for _sp in _spans:
        _s0, _e0 = _sp[0], _sp[1]
        _clash = False
        for _p in _picked:
            if not (_e0 <= _p[0] or _s0 >= _p[1]):     # 有交集
                _clash = True
                break
        if not _clash:
            _picked.append(_sp)

    # 从后往前替换
    _picked.sort(key=lambda x: -x[0])
    out = text
    for _s0, _e0, _name, _url in _picked:
        out = out[:_s0] + "[%s](%s)" % (_name, _url) + out[_e0:]

    return out


def linkify(text):
    """校验 URL + 拦手机型号 + 包 markdown 链接。

    这就是"代码只做格式化"的那一环：
      模型挑机型、说理由 → 这里负责把机型名补成可点的链接、
      把编造的链接降级、把重复的裸地址去掉。
    **不改模型说的话，只修链接形态。**
    """
    text = _strip_phone_models(text)
    text = _clean_urls(text)
    # 🔴 2026-12-01：**不再 import agent（规则版）**。
    #    这里用的是本文件自己的 _linkify_names，纯格式化，零外部依赖。
    text = _linkify_names(text)
    # 补完链接再过一遍校验（防编造 URL / 去重复）
    text = _clean_urls(text)
    # 🔴 2026-12-01：**去掉"链接后面又贴一遍裸地址"的重复。**
    #
    #    实测模型输出：
    #      1. [联想小新Pro14](https://detail.zol.com.cn/2175/...) ¥7999
    #         [https://detail.zol.com.cn/2175/...](https://detail.zol.com.cn/2175/...)
    #    同一行两个一样的链接，页面上很脏。
    #    只删「紧跟在同名链接后面、URL 相同」的那一段，别的一概不动。
    # ① 先处理「[label](url) ¥价 [同一个url](同一个url)」——
    #    整段重复的链接文本，直接删掉第二段（含它的方括号）。
    #    ⚠️ 中间可能夹着价格（`¥7999`），所以 gap 用 [^\n]*? 而不是 \s*。
    def _dedup(m):
        label, url = m.group(1), m.group(2)
        url2 = m.group(4)
        if url.rstrip("/") == url2.rstrip("/"):
            return "[%s](%s)%s" % (label, url, m.group(3))
        return m.group(0)

    text = re.sub(r"\[([^\]]+)\]\((https?://[^)]+)\)([^\n]*?)"
                  r"\[(https?://[^)\]]+)\]\((https?://[^)]+)\)",
                  _dedup, text)
    # ② 再处理「[label](url) 裸url」——把紧跟的裸地址去掉
    #    ⚠️ 必须在 ① 之后，否则 ① 里那段 `[url](url)` 的方括号部分
    #       会先被当成"裸地址"删一半，剩下半个 `[`。
    text = re.sub(r"(\[[^\]]+\]\(https?://[^)]+\))[^\S\n]*(https?://[^\s)\]]+)",
                  lambda m: (m.group(1)
                             if m.group(2).rstrip("/") in m.group(1)
                             else m.group(0)),
                  text)
    return text


def _parse_text_call(text):
    """把「模型写在正文里的工具调用」解析成 (函数名, 参数字典)。

    🔴 2026-12-01：4B 模型对 function calling 格式不稳，实测会输出
        stats(price)          ← 纯文本，没有真的调
        stats(price, min)
        search_models(keyword=联想, budget=8000)
        <tool_call>{"name": "stats", "arguments": {"field": "price"}}</tool_call>

    这些都是"想调但写成了文字"。识别出来代为执行，
    比当普通回答处理（然后被清空成兜底话术）有用得多。

    🔴🔴 2026-12-03：**deepseek 会把工具调用写成 DSML 的 XML 风格。**
       实测用户看到原始乱码：

        <｜DSML｜ calls>
        <｜DSML｜ invoke name="search_models">
        <｜DSML｜ parameter name="budget">12000</｜DSML｜ parameter>
        <｜DSML｜ parameter name="cat">游戏本</｜DSML｜ parameter>

       这是 deepseek 内部的多标签调用协议（DSML = DeepSeek Markup
       Language），走原生 function calling 应该由 API 层解析掉。
       但客户端封装有时没兜住，模型就把原始标签吐进了正文。

       ⚠️ 注意那个「｜」是全角竖线 U+FF5C，不是 ASCII 的 |。
          正则必须同时兼容半角/全角，否则匹配不到。

    返回 None 表示不是工具调用。
    """
    if not text:
        return None
    t = text.strip()

    # ⓪ DSML XML 风格（deepseek）
    #    <｜DSML｜ invoke name="search_models">
    #      <｜DSML｜ parameter name="budget">12000</｜DSML｜ parameter>
    #    </｜DSML｜ invoke>
    _P = r"[|｜]\s*DSML\s*[|｜]"        # 半角/全角都吃
    m = re.search(_P + r"\s*invoke\s+name\s*=\s*[\"']?([a-z_]+)[\"']?", t)
    if m:
        fn = m.group(1)
        if fn in ("search_models", "get_model", "show_table", "stats",
                  "list_parts"):
            args = {}
            # 取 invoke 之后的内容
            tail = t[m.end():]
            for pm in re.finditer(
                    _P + r"\s*parameter\s+name\s*=\s*[\"']?([a-z_]+)[\"']?"
                    r"\s*>(.*?)</" + _P + r"\s*parameter\s*>",
                    tail, re.S | re.I):
                k = pm.group(1).strip()
                v = pm.group(2).strip()
                if re.fullmatch(r"-?\d+", v):
                    args[k] = int(v)
                elif re.fullmatch(r"-?\d+\.\d+", v):
                    args[k] = float(v)
                elif v.lower() in ("true", "false"):
                    args[k] = (v.lower() == "true")
                else:
                    args[k] = v.strip("'\"")
            return fn, args

    # ① JSON 形态：{"name": "...", "arguments": {...}}
    m = re.search(r'\{\s*"name"\s*:\s*"([a-z_]+)"\s*,\s*"arguments"\s*:\s*'
                  r'(\{.*?\})\s*\}', t, re.S)
    if m:
        try:
            return m.group(1), json.loads(m.group(2))
        except Exception:
            pass

    # ② 函数调用文本：stats(price) / search_models(keyword=联想, budget=8000)
    m = re.match(r"^`?([a-z_]+)\s*\((.*?)\)`?\s*(?:<tool_call>)?\s*$",
                 t, re.S)
    if not m:
        return None
    fn = m.group(1)
    if fn not in ("search_models", "get_model", "show_table", "stats",
                  "list_parts"):
        return None
    raw = m.group(2).strip()
    args = {}
    if raw:
        # 位置参数：stats(price) → field=price
        if "=" not in raw:
            first = raw.split(",")[0].strip().strip("'\"")
            if fn == "stats":
                args["field"] = first
            elif fn == "get_model":
                args["name"] = first
            elif fn == "list_parts":
                args["kind"] = first
            elif fn == "search_models":
                args["keyword"] = first
        else:
            # 关键字参数：keyword=联想, budget=8000
            for kv in re.split(r"[,，]\s*", raw):
                if "=" not in kv:
                    continue
                k, v = kv.split("=", 1)
                k = k.strip()
                v = v.strip().strip("'\"")
                if re.fullmatch(r"-?\d+", v):
                    args[k] = int(v)
                elif v.lower() in ("true", "false"):
                    args[k] = (v.lower() == "true")
                else:
                    args[k] = v
    return fn, args


def _looks_statistical(text):
    """判断这句话是不是在问统计量或要清单。

    🔴 2026-12-02：用于兜底 —— 这类问题模型不调工具就会编数字。
       实测「库里有哪些品牌」编了「惠普 38 台」（真实 26 台）。

    ⚠️ 2026-12-02 补充：**清单请求也算。**
       实测「把所有机型列出来」没被识别 → 模型整段输出方法论 →
       被清理后变空 → 走兜底话术「换个说法」。
       用户问的是清单，不是要一句"换个说法"。
    """
    s = str(text or "")
    return bool(re.search(
        # 统计量
        r"几台|多少台|有几|多少个|哪些品牌|品牌分布|"
        r"分布|最便宜|最贵|平均|统计|一共|总共|"
        r"数量|占比|"
        # 清单请求
        r"列(?:出|一)?(?:来|下)|列出|都列|全列|"
        r"所有机型|全部机型|所有的|全部的|都有哪些|都有什么", s))


def _strip_reasoning(text):
    """清掉回答里泄漏的**内部推理**（不是工具调用，是"我怎么想"）。

    🔴 2026-12-02 实测「把所有机型列出来」，模型没调工具，直接输出：

        库里没有「所有机型」这个说法 —— 它是按品类组织的。
        要清单，就该说「把游戏本列出来」…
        所以：**问所有，要先判是全库还是某品类**。
        判据：品类词在问里，就按那个查；
        ⚠️ 但注意：全库是 stats，不是 list

    这些是它自己的思考过程，用户完全看不懂也不需要。

    ⚠️ 提示词里已经写了「不要输出思考过程」，但 4B 模型不总听。
       代码层兜住：按行过滤掉带这些标记的段落。

    判据（实测归纳，宁可少删不可多删）：
      · 行首是「判据：」「所以：」「所以我要」「⚠️ 但注意」「注意：」
      · 行首是「要清单，就该」「「X」是泛泛的」这类自我解释
      · 含「这句话」「这个问法」「用户在问」的元讨论
    """
    if not text:
        return text
    # 🔴 2026-12-02：**检测死循环式重复，整段丢。**
    #
    #    实测「太贵了」模型陷入循环，同一句重复 4 遍：
    #      「「太贵了」是陈述，不是疑问。判据：给预算数字。
    #        「太贵了」是用户在否定当前条件，不是在陈述价格。
    #        所以要否定它，然后给新的。
    #        （以上三行 ×4 遍）」
    #    最后还断在半句「判据：」上。
    #
    #    这种输出对用户毫无价值，而且说明模型已经失控。
    #    判据：非空行里，重复行占比 > 40% → 整段丢。
    _all_lines = [x.strip() for x in str(text).split("\n") if x.strip()]
    if len(_all_lines) >= 4:
        _uniq = len(set(_all_lines))
        if _uniq <= len(_all_lines) * 0.6:
            return ""
    # 含「判据：」但不在行首（说明是嵌在推理里的）
    if str(text).count("判据：") >= 2 or str(text).count("判据:") >= 2:
        return ""
    # 🔴 2026-12-02：**整段都在讲方法论 → 直接丢。**
    #
    #    实测「把所有机型列出来」，模型整段输出：
    #      「库里没有「所有机型」这个说法 —— 它是按品类组织的。
    #        没有品类词，就查全库。
    #        「列」是输出动作，「统计」是处理动作。
    #        （这是在教你怎么判，不是在说答案。）」
    #    —— 用户问的是清单，它给的是一篇方法论。
    #    这种整段丢，比逐行删干净（逐行删会留残渣）。
    _ALL_META = re.compile(
        r"库里没有「[^」]*」这个说法|"
        r"这个说法 —— 它是按|"
        r"是在教你怎么|不是在说答案|"
        r"是输出动作|是处理动作")
    if len(_ALL_META.findall(str(text))) >= 2:
        return ""
    _PAT = re.compile(
        r"^\s*(?:"
        r"判据[:：]|所以[:：]|所以我要|所以我(?=要|该|得|需要)|"
        r"⚠️\s*但注意|"
        r"要清单[，,]\s*就该|"
        r"「[^」]*」是泛泛的|"
        r"这句(?:话|问法)|这个问法|用户在问|用户说的|"
        r"我(?:应该|要|需要|得)(?:先|再|去)|"
        r"先判|先看(?:一下)?是|先查(?:一下)?是"
        r")")
    # ⚠️ 不要删「注意：」—— 那是给用户的正常提醒
    #    （「注意：这台内存是板载的，不能升级」是有效信息）
    #    只删带 ⚠️ 符号且讲方法论的「⚠️ 但注意：全库是 stats，不是 list」
    _kept = []
    for ln in str(text).split("\n"):
        if _PAT.match(ln):
            continue
        # 含元讨论但不像正常回答的长句，也丢
        if len(ln) > 20 and re.search(
                r"(这句话|这个问法|用户(?:在问|说的)|判据是|我判断)", ln):
            continue
        # 🔴 补充判据：整行在讨论"该怎么问/该查什么工具"
        #    实测残留「查全库是 stats，不是 list」「要清单，就该说…」
        if re.search(r"(?:是\s*stats|不是\s*list|不是\s*stats|"
                     r"该说「|要清单[，,]|就要查全库|"
                     r"把问题变成「)", ln):
            continue
        # 🔴 2026-12-02 补充：**元讨论**（讲自己怎么想的）
        #    实测「（这是在教你怎么判，不是在说答案。）」
        #         「「列」是输出动作，「统计」是处理动作。」
        if re.search(r"(?:这是在教|不是在说答案|"
                     r"是输出动作|是处理动作|"
                     r"就查全库|没有品类词，就)", ln):
            continue
        # 括号里整句在讲方法论 → 丢
        if re.fullmatch(r"\s*[（(][^）)]*(?:教你怎么|不是在说|动作|判据)[^）)]*[）)]\s*",
                        ln):
            continue
        # 🔴 2026-12-02 补充：**括号里的自我提醒**（讲"不要怎么说"）
        #    实测「（注意：不要说「我猜你想要五千左右的」——那是编的，数字…）」
        if re.match(r"\s*[（(]\s*(?:注意|提示|PS|附)[:：]", ln):
            continue
        _kept.append(ln)
    out = "\n".join(_kept).strip()
    # 🔴 2026-12-02：**逐行删不够，会留残渣。**
    #
    #    实测清完剩下：
    #      「问「有多少台」要 。问「平均多少钱」要 。问「最贵的」要 。」
    #    —— 工具名被删了，句子变得不完整，比不删更糟。
    #
    #    判据：清完之后如果**大部分行都像方法论**（含「问「X」要」这种模板），
    #    说明整段都是在讲它自己怎么想的 → 整段丢掉。
    _lines = [x for x in out.split("\n") if x.strip()]
    if _lines:
        _meta = sum(1 for x in _lines if re.search(
            r"要\s*search_models|要\s*stats|要\s*get_model|"
            r"要\s*show_table|问「[^」]*」要|该说「|就要查", x))
        if _meta >= max(2, len(_lines) * 0.4):
            return ""
    return out


def _strip_tool_xml(text):
    """清掉回答里残留的"伪工具调用"。

    🔴 2026-12-01 用户实测：回答末尾直接出现
        <tool_call>
        {"name": "search_models", "arguments": {"keyword": "宏碁", ...}}
        </tool_call>
       这是模型把函数调用**当文本写出来了**，用户完全看不懂。

    触发条件：模型连续调了很多轮工具（查询多个品牌），
    上下文里堆满 tool_calls 样板，最后一轮没给 tools，它就继续模仿。

    处理：
      · 整段 <tool_call>…</tool_call> 删掉
      · 只有 JSON 没有标签的（{"name": "...", "arguments": ...}）也删
      · 删完如果空了，给一句人话，不要让用户看到空白
    """
    if not text:
        return text
    out = re.sub(r"<tool_call>.*?</tool_call>", "", text, flags=re.S)
    out = re.sub(r"<tool_call>.*$", "", out, flags=re.S)
    out = re.sub(r"</tool_call>", "", out)

    # 🔴🔴 2026-12-03：**清掉 deepseek 的 DSML 标签。**
    #
    #    用户实测向导模式输出乱码，原文：
    #      <｜DSML｜ calls>
    #      <｜DSML｜ invoke name="search_models">
    #      <｜DSML｜ parameter name="budget">12000</｜DSML｜ parameter>
    #
    #    这是 deepseek 原生 function calling 的标签，正常应由 API 层解析，
    #    但如果它漏到正文，必须清掉 —— 用户看到的就是一堆尖括号。
    #
    #    ⚠️ 「｜」是全角竖线 U+FF5C，正则要兼容半角。
    #    这里同时清「整段 invoke 块」和「零散标签」。
    _P = r"[|｜]\s*DSML\s*[|｜]"
    # ① 整块：<｜DSML｜ invoke ...> 到对应的 </｜DSML｜ invoke>
    out = re.sub(r"<" + _P + r"\s*invoke\b.*?</" + _P
                 + r"\s*invoke\s*>", "", out, flags=re.S | re.I)
    # ② 圆括号式的 parameter 整块（含它的值）——
    #    只删标签会留下裸参数值（「游戏本」「8000」散落在正文里），
    #    比原来的乱码更莫名其妙。所以标签+内容一起删。
    out = re.sub(r"<" + _P + r"\s*parameter\b[^>]*>.*?</" + _P
                 + r"\s*parameter\s*>", "", out, flags=re.S | re.I)
    # ③ 自闭合/未闭合的 invoke 起点到文末（模型输出被截断时）
    out = re.sub(r"<" + _P + r"\s*(?:invoke|parameter)\b[^>]*>.*\Z",
                 "", out, flags=re.S | re.I)
    # ④ 零散标签与孤立行（<｜DSML｜ calls> 这种）
    out = re.sub(r"</?" + _P + r"[^>\n]*>", "", out)
    # ⑤ 兜底：只剩「｜DSML｜」字样的行
    out = re.sub(r"(?m)^.*" + _P + r".*$", "", out)

    # 裸的 {"name": ..., "arguments": ...} 也算
    out = re.sub(r'\{\s*"name"\s*:\s*"[a-z_]+"\s*,\s*"arguments"\s*:\s*\{.*?\}\s*\}',
                 "", out, flags=re.S)
    # 🔴 2026-12-01 补：**纯函数调用文本**（没有 XML 标签的那种）。
    #    实测回答只有一行 `stats(price, min)` —— 模型把调用写成了正文。
    #    只认本文件真实存在的工具名，避免误删正常内容里的括号。
    _TOOL_NAMES = ("search_models", "get_model", "show_table", "stats",
                   "list_parts")
    for _tn in _TOOL_NAMES:
        out = re.sub(r"(?m)^\s*%s\s*\([^)]*\)\s*$" % _tn, "", out)
        out = re.sub(r"`?%s\s*\([^)]*\)`?" % _tn, "", out)
    out = out.strip()
    if not out:
        return "这个我没查清楚，能再具体一点吗？（比如要哪个品牌、预算多少）"
    return out


def warmup():
    """预热：跑一次最短的模型调用，把模型加载进内存（省首次 7 秒）。

    ⚠️ 这里不能调 call_model —— 那个函数已经并入 _chat_tools
       （工具调用架构统一走一个入口，避免两处各写一份 payload）。
    """
    try:
        _chat_tools([{"role": "user", "content": "hi"}], tools=None, npred=5)
        return True
    except Exception:
        return False


# ══════════════════════════════════════════════════════════════════
# 入口
# ══════════════════════════════════════════════════════════════════

# 🔴🔴 2026-12-03：**从 4 提高到 8。**
#
#    实测台式机：模型第一轮就并行调 6-7 个 list_parts（查各类配件），
#    第二轮再补几个，第三轮想说点什么，第四轮就到底了 ——
#    结果**始终轮不到 build_pc 出单**，只能靠代码兜底。
#
#    直接问模型「下一步该做什么」，它答得完全正确：
#      「下一步调用 list_parts 查 CPU/主板/内存…，参数填好后用 build_pc 出装机单」
#    说明它知道该干什么，是轮数不够它做完。
#
#    用户要求「给模型完全权限」—— 那就别用轮数卡它。
#    8 轮的代价是极端情况下慢一点，但正常请求 3-4 轮就收敛。
MAX_TOOL_ROUNDS = 8


def _chat_tools(msgs, tools=None, npred=None):
    """带 tools 的一次模型调用，返回整个 message（可能是 tool_calls）。

    🔴 2026-12-03：**改成走 llm_backend 适配层。**

       原因：要能切换后端（本地 Ollama ↔ 阿里云百炼），
       而两者的请求格式和 tool_calls 结构都不一样：

          Ollama:  options.num_predict / arguments 是对象
          百炼:    max_tokens / arguments 是 JSON 字符串

       适配层把两边统一成 Ollama 结构返回，
       所以调用方（answer/loop）一行都不用改。

       切换方式（环境变量）：
         $env:WB_BACKEND='bailian'
         $env:BAILIAN_API_KEY='sk-xxx'
         $env:MODEL='deepseek-v4.1-flash'

       不设 WB_BACKEND 就是原来的本地 Ollama，行为完全不变。
    """
    try:
        import llm_backend as _LB
        out = _LB.chat(msgs, tools=tools,
                       npred=npred or NUM_PREDICT_LIST, num_ctx=NUM_CTX)
        _msg = {"content": out.get("content") or "",
                "tool_calls": out.get("tool_calls") or []}
    except Exception as e:                                   # noqa: BLE001
        # 适配层整体失败（两个后端都挂了）→ 抛给上层，让 answer 报错
        raise RuntimeError("模型调用失败：%s" % str(e)[:200])

    # 🔴 2026-12-01 诊断：把这轮的原始返回打出来。
    #    排查「模型明明有工具却不调」用的。
    #
    # 🔴 2026-12-03：**补上调用参数。**
    #    原来只打工具名，排查「超预算机型怎么混进来的」时看不到
    #    show_table 传的序号是多少，只能靠猜。
    #    参数很短（几个数字），打出来不影响日志体积。
    try:
        _calls = _msg.get("tool_calls") or []
        _desc = []
        for _c in _calls[:6]:
            _fn = _c.get("function") or {}
            _nm = _fn.get("name")
            _ar = _fn.get("arguments")
            if isinstance(_ar, dict):
                _s = json.dumps(_ar, ensure_ascii=False)
            else:
                _s = str(_ar)
            _desc.append("%s(%s)" % (_nm, _s[:60] if len(_s) > 60 else _s))
        print("[_chat_tools] tools=%d msgs=%d → %s content=%r"
              % (len(tools or []), len(msgs),
                 _desc or "[]",
                 (_msg.get("content") or "")[:60]), flush=True)
    except Exception:
        pass
    return _msg


def _short_spec(sp, limit=60):
    """把 spec 压到 limit 字以内，**不能从词中间切断**。

    🔴 2026-12-01 用户反馈：「… RTX5050 16 寸 2560×1600 180Hz 100% s」
       这行字从中间断层分开了。

       根因是 `str(spec)[:60]` 硬切字符：
       完整 spec「… 2560×1600 IPS 300Hz 100% DCI-P3」68 字，
       切到第 60 字正好落在「100」—— 后半截 `% DCI-P3` 没了。

       修法：**从后往前找最近的"安全断点"**（空格 / · / 寸），
       在断点处切开并补「…」。这样永远不会把一个词切成两半，
       同时尽量保留内容（不用按 `·` 整段丢，那样 68 字只剩 22 字）。
    """
    sp = str(sp or "").strip()
    if not sp or len(sp) <= limit:
        return sp
    cut = sp[:limit]
    # 从后往前找安全断点：空格、中点、寸、冒号
    for i in range(len(cut) - 1, int(limit * 0.45), -1):
        if cut[i] in " ·、,：:":
            return cut[:i].rstrip(" ·、,：:") + " …"
    # 实在找不到断点（一整串没空格的型号名）→ 直接截，但别切在数字/百分号中间
    if cut and cut[-1].isdigit():
        j = len(cut) - 1
        while j > 0 and cut[j].isdigit():
            j -= 1
        cut = cut[:j]
    return cut.rstrip() + " …"


def _card_notes(o):
    """卡片的 pro/con 来源：实时计算，不读 json 缓存。

    🔴 2026-12-03：用户实测「未查到能效备案，每次怎么都显示」。
       machine_pool.json 里 154 台机型的 derivedNotes 固化了这条 con
       （采集时算好写进去的），改 derive_notes.py 不影响已存内容。
       这里走 core._fresh_notes 按当前规则重算。

    算不出来时退回缓存 —— 总比卡片一片空白强。
    """
    try:
        import core as _c
        return _c._fresh_notes(o)
    except Exception:
        return o.get("derivedNotes") or []


def to_card(o):
    """机型 → 前端卡片用的结构化数据。

    🔴 2026-12-01 用户要求：
       「结构化输出交给代码，模型不用做，模型负责挑选数据」

    模型只挑「第几台」，这里把那些机型整理成前端能直接渲染的结构。
    前端拿 cards 就能自己排版（卡片/列表/移动端都行），
    不用去解析 markdown 表格 —— 这也是前端同事能只改前端的前提。

    字段：
      name   显示名（去掉名字里的价格尾巴；同型号不同版本带「触控版」标记）
      price  到手价（数字，不含 ¥）
      url    真实链接（**代码给的，不是模型编的**）
      spec   配置摘要（安全截断，不会把「100% DCI-P3」切成「100」）
      cat    品类中文名
      pro/con 规格推导出的好处/短板（可能为空）
    """
    return {
        "name": display_name(o),
        "price": o.get("price"),
        "url": o.get("url") or "",
        # 2026-12-04：电商购买链接（ZOL 页面提取，jd/taobao/series）
        "buyUrl": o.get("buyUrl") or "",
        "buyUrlKind": o.get("buyUrlKind") or "",
        "spec": _short_spec(o.get("spec"), 60),
        # 2026-12-04：补硬参数，让模型能回答「续航怎么样」
        "brand": o.get("brand") or "",
        "batteryWh": o.get("batteryWh"),
        "weightKg": core.effective_weight(o),
        "cat": CAT_CN.get(o.get("cat") or "", o.get("cat") or ""),
        # 🔴 2026-12-03：走实时计算，不读旧缓存。
        #    用户实测「未查到能效备案，每次怎么都显示」——
        #    machine_pool.json 里 154 台机型的 derivedNotes 固化了这条 con，
        #    而卡片（前端展示 + 模型看）都从这里取 pro/con。
        #    core._fresh_notes 按当前规则重算，已删掉能效那条。
        "pro": [str(x.get("text")) for x in _card_notes(o)
                if x.get("kind") == "pro" and x.get("text")][:4],
        "con": [str(x.get("text")) for x in _card_notes(o)
                if x.get("kind") == "con" and x.get("text")][:4],
    }


def answer(user_text, known=None, asked=None, last_stage=None,
           seen=None, focus=None, verbose=False, history=None,
           session_id=None):
    """纯模型入口 —— 模型自己调工具查数据。

    🔴🔴 2026-12-01 架构回调（用户纠正）：

      用户原话：「为什么还是看词表？模型不能去理解吗」

      查证：
        · route-v10-q8 的 capabilities 里就有 'tools'
        · 给它对话历史后，实测它能正确理解
            「告诉我前五台」→ search_models(keyword=联想, budget=8000, limit=5)
            「这几台有什么短板」→ search_models(keyword=联想, budget=8000)
            「第二台和第三台比一下」→ 直接说出第二台是拯救者R9000P
        · 而正则词表永远补不完（前五台/这几台/头三个/其中的…）

      所以改回 63f2dc9 的设计（那次 f46a643「提速 4.7 倍」把工具调用
      换成了正则预查，从那之后就开始堆词表，堆到今天）。

      **代码只做两件事：执行查询、格式化结果。**
      判断用户要什么、该查什么、该怎么说 —— 全部交给模型。
    """
    t0 = time.time()
    build_index()

    kn = dict(known or {})

    # 🔴 2026-12-02：**纯情绪/无信息输入，直接回应，不调模型。**
    #
    #    实测「太贵了」：模型陷入死循环，单次调用 13.5 秒、
    #    输出 818 字符的自我推理（同一句重复 4 遍），
    #    清理后还得重问，整条请求 14 秒 —— 用户等 14 秒得到一句
    #    「想要什么价位？」。
    #
    # 🔴🔴 2026-12-03：**删掉情绪输入快路径。**
    #
    #    原来这里用正则判断「太贵了/再便宜点/换个别的」这类短句，
    #    命中就**完全跳过模型**，返回一句写死的「想要什么价位？给个预算区间…」。
    #
    #    用户要求：「你是不是又限制deepseek理解意图了，放开，
    #              这种强的模型一般是不会出错的，给模型完全权限」
    #
    #    当初加这个快路径的理由是：4B 模型对「太贵了」会死循环
    #    （输出 818 字符同一句重复 4 遍，14 秒还得不到有用回答）。
    #    现在换 deepseek 了，这个理由不成立 —— 它能结合上下文理解
    #    「太贵了」是在否定当前推荐，并主动给更便宜的方案。
    #
    #    代码不该替模型判断"这句话是什么意思"。

    # ── 组装消息：系统提示 + 历史 + 这一句 ──
    msgs = [{"role": "system", "content": SYS}]

    # 🔴 关键：**把对话历史给模型**。它靠这个理解"前五台""这几台""第二台"。
    #    以前 history 参数一直存在但从未使用，模型每轮都是失忆的。
    _hist = [h for h in (history or [])
             if h.get("role") in ("user", "assistant") and h.get("content")]
    for h in _hist[-8:]:
        msgs.append({"role": h["role"], "content": str(h["content"])[:1500]})

    # 上一轮定下的条件（模型也需要知道，避免重复问）
    _ctx = []
    if kn.get("budget"):
        _ctx.append("预算 %s 元" % kn["budget"])
    if kn.get("brand"):
        _ctx.append("品牌 %s" % kn["brand"])
    if kn.get("cat"):
        _ctx.append("品类 %s" % CAT_CN.get(kn["cat"], kn["cat"]))
    if kn.get("_lastFocus"):
        try:
            _o = core.get_offer(kn["_lastFocus"])
            if _o:
                _ctx.append("刚才在说「%s」" % _o.get("name"))
        except Exception:
            pass

    # 🔴🔴 2026-12-03：**告诉模型「已经推荐过哪些」，否则「换一台」会推同一台。**
    #
    #    实测：连问「5000以内的游戏本」→「换一台」→「再换一台」，
    #    三次都是「机械革命无界15X Pro」。
    #    模型不知道哪些已经给用户看过了，自然又推同一台。
    #
    #    seen 里存的是 url 或机型名（见出口的累积逻辑）。
    #    这里转成人能读的名字，附在提示里。
    _seen_names = []
    _seen_params = []   # 2026-12-04：给模型看硬参数
    for _sv in (seen or [])[-12:]:
        _sv = str(_sv)
        if _sv.startswith("http"):
            _o2 = None
            try:
                for _cand in build_index()["pool"]:
                    if _cand.get("url") == _sv:
                        _o2 = _cand
                        break
            except Exception:
                pass
            if _o2:
                _seen_names.append(_o2.get("name"))
                # 2026-12-04：顺手收集硬参数，模型才能回答「电池多大」
                _pp = []
                if _o2.get("batteryWh"):
                    _pp.append("电池%gWh" % _o2["batteryWh"])
                _wk = core.effective_weight(_o2)
                if _wk:
                    _pp.append("%gkg" % _wk)
                if _o2.get("chip"):
                    _pp.append(str(_o2["chip"])[:16])
                if _pp:
                    _seen_params.append("%s(%s)"
                                        % (str(_o2.get("name"))[:20],
                                           ",".join(_pp)))
        else:
            _seen_names.append(_sv)
    if _seen_names:
        _ctx.append("已经给用户看过：%s" % "、".join(_seen_names[:8]))
        # 2026-12-04：参数在 seen 转换时已收集（见 _seen_params）
        if _seen_params:
            _ctx.append("它们的参数：%s" % "；".join(_seen_params[:5]))

    # 🔴🔴 2026-12-03：**_ctx 原来是死代码 —— 拼好了但从来没发给模型。**
    #
    #    实测后果：
    #      · 模型看不到「上一轮定下的预算/品牌/品类」→ 会重复问已经说过的
    #      · 模型看不到「已经推荐过哪些」→「换一台」推同一台
    #        （连问三次「换一台」，三次都是机械革命无界15X Pro）
    #
    #    这里把 _ctx 拼成一段上下文，附在用户这句话后面一起发。
    #    不塞进 SYS（SYS 要保持通用），也不塞进历史（历史是给指代用的）。
    if _ctx:
        _user_block = (user_text or "") + "\n\n（当前上下文：%s）" % "；".join(_ctx)
    else:
        _user_block = user_text or ""
    msgs.append({"role": "user", "content": _user_block})

    # ── 工具调用循环 ──
    try:
        from pure_tools import TOOLS, TOOL_IMPL
        import pure_tools as _TOOL_MOD
        # 🔴 把"这一轮属于哪个用户"告诉工具层。
        #    「前五台」是下一轮才问的，那时已经是新线程/新请求了，
        #    工具层要靠 uid 找回上一轮搜出来的那批机型。
        import pure_tools as _pt
        _pt.set_session(session_id or "anon")
    except Exception as _e:
        # 🔴 2026-12-01：**这里原来静默吞掉，害惨了。**
        #    实测：服务里这一行 import 抛异常（被 except 吃掉），
        #    TOOLS 变成空列表 → 模型拿不到任何工具 → 开始凭印象编数字
        #    （「最便宜 ¥3999」「RTX5060 有 12 台」「平均 ¥6800」全是假的），
        #    还会自称「数据来源：全库统计」。
        #    而直接调用脚本却一切正常 —— 因为那边 import 成功。
        #    查了几个小时才定位到这一行。
        #
        #    教训：降级可以，但**必须留痕**，否则症状会伪装成"模型变笨了"。
        import traceback as _tb
        print("[agent_pure] 工具层导入失败，降级为无工具模式：\n%s"
              % _tb.format_exc()[-800:], flush=True)
        TOOLS, TOOL_IMPL = [], {}

    reply = ""
    used = []
    tables = []          # 模型调 show_table 时，代码渲染好的表格
    pc_builds = []       # 2026-12-03：模型调 build_pc 时的装机单（台式机）
    cards = []           # 结构化卡片（给前端渲染，见 to_card）
    stats_src = []       # stats 工具返回的原文（出口核对模型有没有丢数字）
    # 🔴 2026-12-02：**第 1 轮给较小的 num_predict。**
    #
    #    实测「把所有机型列出来」：
    #      第1轮 13664ms，写了 **1329 字**的推理（被清理了，用户看不到）
    #      第2轮 482ms，调 stats
    #      第3轮 878ms，正常回答
    #      总 15.5 秒 —— 13.7 秒全浪费在生成那段没人看的推理上。
    #
    #    第 1 轮的任务只是「决定调哪个工具」，不需要长文本。
    #    工具调用本身约 114 token，给 200 足够。
    #    （前面几轮都可能只调工具，所以统一 200；
    #      最后一轮不带工具时才用 NUM_PREDICT_LIST 给足空间。）
    npred = NUM_PREDICT_LIST
    _rounds_done = 0

    for _round in range(MAX_TOOL_ROUNDS):
        _rounds_done = _round + 1
        # 🔴 2026-12-02：前几轮限制生成长度 —— 避免模型在"决定调哪个工具"时
        #    写长篇推理（实测「把所有机型列出来」第1轮写了 1329 字、花 13.7 秒）。
        #
        # 🔴🔴🔴 2026-12-03：**这是台式机路径全部问题的总根因。**
        #
        #    deepseek-v4.1-flash 是**推理模型**，思考过程单独算 token。
        #    直接调 API 实测（问「预算8000配台式机」，已给配件数据）：
        #
        #      completion_tokens: 442
        #        ├─ reasoning_tokens: 340   ← 思考
        #        └─ text_tokens:      101   ← 正文/工具调用只剩这些
        #      content: ''                  ← 正文被截空
        #
        #    而它的 reasoning_content（901 字符）写的是：
        #      "Budget 8000 for gaming. Let's build a good config.
        #       Considerations: RTX 5060 Ti 16G ¥3599 (n=13)…
        #       CPU: Ryzen 5 7500F ¥1239 (n=6) with B650M board…"
        #      —— 模型干得很好，是在认真算预算、挑型号。
        #
        #    420 是给非推理模型定的额度，思考一轮就吃光了。
        #    改成 1600（思考约 500 + 输出约 1100），最后一轮 2400。
        _np = 4000 if _round < MAX_TOOL_ROUNDS - 1 else NUM_PREDICT_LIST
        try:
            m = _chat_tools(msgs, tools=TOOLS, npred=_np)
        except Exception as e:
            reply = "（模型调用失败：%s）" % str(e)[:80]
            break

        calls = m.get("tool_calls") or []

        # 🔴 2026-12-01：**模型有时把工具调用写成文本，而不是真的调。**
        #
        #    实测「平均价格多少」「最便宜的笔记本多少钱」：
        #      tool_calls=[]，content='stats(price)\n<tool_call>'
        #    它想调 stats(price)，但格式写错了，系统收不到。
        #    原来的处理是当普通回答 → 被 _strip_tool_xml 清空 → 兜底话术
        #    → 用户问价格，系统回「我没查清楚」。
        #
        #    这是模型的固有倾向（4B 模型对 function calling 格式不稳），
        #    提示词改了两轮仍会复发。**代码层兜住**：
        #    识别这种文本，解析成调用，代它执行，再让它基于结果作答。
        if not calls:
            _txt = (m.get("content") or "").strip()
            _parsed = _parse_text_call(_txt)
            if _parsed:
                print("[agent_pure] 模型把调用写成了文本，代为执行：%r → %s"
                      % (_txt[:50], _parsed), flush=True)
                _fn, _args = _parsed
                # ⚠️ 必须带 id 和 function.index —— Ollama 会校验这两项，
                #    缺了下一轮直接 HTTP 400（实测 5/5 全挂）。
                calls = [{"id": "txtcall_%d_%d" % (int(t0), _rounds_done),
                          "function": {"index": 0, "name": _fn,
                                       "arguments": _args}}]
                m = {"content": "", "tool_calls": calls}

        if not calls:
            # 🔴 2026-12-02：**统计类问题一次工具都没调 → 强制再问一轮。**
            #
            #    实测「库里有哪些品牌」：
            #      模型一次工具都没调，直接答
            #        「库里有 227 台，联想 101 台、华硕 39 台、惠普 38 台、
            #          机械革命 24 台…」
            #      而真实值是「惠普 26 台、机械革命 20 台」。
            #      —— 它凭印象编了数字，而且编得很像真的。
            #
            #    SYS 里写了「任何数字在工具返回之前都是未知的」，
            #    但 4B 模型不总遵守。代码层兜住：
            #    这类问题如果一轮工具都没调，塞一条提醒再问一次。
            _rep = (m.get("content") or "").strip()
            if (not used and _rep and _looks_statistical(user_text)):
                print("[agent_pure] 统计类问题没调工具，强制重查：%r"
                      % _rep[:50], flush=True)
                msgs.append({"role": "assistant", "content": _rep})
                msgs.append({"role": "user", "content":
                             "（系统提示）这个回答里的数字没查过。"
                             "请先调用工具拿到真实数据，再重新回答。"})
                continue
            reply = _rep
            break

        # 模型要查数据 → 执行，把结果喂回去
        #
        # 🔴 2026-12-01：**带 tool_calls 的那一轮，如果 content 里已经有
        #    数字结论，就丢掉它**（那是没查就猜的）。
        #
        #    实测「最便宜的笔记本多少钱」：
        #      第1轮 tool_calls=['stats']，content 里已经写了
        #        「库里最便宜的笔记本是 2999 元。」
        #      这个猜错的答案回填进上下文 → 后面两轮一直沿用 2999
        #      （真实是 1999）。
        #
        #    ⚠️ 但不能无脑清空：清空后模型有时直接不给答案了
        #       （实测「平均价格多少」变成兜底话术）。
        #       所以只丢"带数字结论"的那部分，普通说明保留。
        _c = (m.get("content") or "").strip()
        if _c and re.search(r"\d", _c):
            print("[agent_pure] 丢弃 tool_calls 同轮的数字猜测：%r" % _c[:60],
                  flush=True)
            _c = ""
        msgs.append({"role": "assistant",
                     "content": _c,
                     "tool_calls": calls})
        for c in calls:
            fn = (c.get("function") or {})
            name = fn.get("name")
            # 🔴 2026-12-03：把本次调用的真实 id 记下来。
            #    百炼要求 tool 消息的 tool_call_id 与 assistant.tool_calls[i].id
            #    一一对应；同名工具调两次时，只传 tool_name 会分不清。
            _cid = c.get("id") or ("call_%d" % len(used))
            args = fn.get("arguments")
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except Exception:
                    args = {}
            args = args or {}
            impl = TOOL_IMPL.get(name)
            if impl:
                try:
                    result = impl(**args)
                except Exception as e:
                    result = "工具出错：%s" % str(e)[:100]
            else:
                result = "没有这个工具：%s" % name
            used.append({"tool": name, "args": args})

            # 🔴 收集结构化卡片给前端（用户要求：结构化输出由代码做）。
            #    show_table 挑中的机型挂在工具层的 last_picked 上，
            #    这里直接取 —— 不按名字反查池子，准且不会漏。
            #
            # 🔴 2026-12-02：**search_models 的结果也收。**
            #    实测模型常常只调 search_models 就直接用文字推荐，
            #    不走 show_table → cards 为空 → 前端拿不到结构化数据。
            #    从 search 的返回里取前几台兜住。
            try:
                if name == "show_table":
                    for _o in (_TOOL_MOD.get_last_picked() or []):
                        _c = to_card(_o)
                        if _c["url"] and not any(c.get("url") == _c["url"]
                                                 for c in cards):
                            cards.append(_c)
                elif name == "search_models" and isinstance(result, str):
                    _j = json.loads(result)
                    # 🔴🔴 2026-12-03：**按 id 匹配，不按名字。**
                    #
                    #    实测事故：用户问「8000块打游戏，要独显」，
                    #    模型回「8000 以内带独显的游戏本…」，但卡片里有一台 ¥8848。
                    #
                    #    根因：库里同名不同价的机型（6 组），例如
                    #      联想拯救者（i714650HX/16G/RTX4050/16.0"）
                    #        ├─ zol-2103841  ¥8848
                    #        └─ zol-1974296  ¥7499
                    #    原来按 display_name 反查，setdefault 只留第一台（¥8848），
                    #    于是 search 筛出的 ¥7499 被替换成了 ¥8848。
                    #
                    #    改法：按 id 精确匹配。优先用 _last_items()（完整对象），
                    #    它的顺序就是 search 的返回顺序，和 n 一一对应。
                    _by_id = {}
                    for _o in build_index()["pool"]:
                        _by_id[str(_o.get("id"))] = _o
                    _last = _TOOL_MOD.get_last_items_snapshot() or []
                    _name_fallback = {}
                    for _o in _last:
                        _name_fallback[display_name(_o)] = _o
                    for _qi, _it in enumerate((_j.get("items") or [])[:5]):
                        # ① 先用 _last_items 的位置（最准，和 n 对应）
                        _o = None
                        _n = _it.get("n")
                        if isinstance(_n, int) and 1 <= _n <= len(_last):
                            _o = _last[_n - 1]
                        # ② 再用 id
                        if _o is None and _it.get("id"):
                            _o = _by_id.get(str(_it.get("id")))
                        # ③ 最后才按名字（且只在 _last 范围内，避免串到同名的贵机型）
                        if _o is None:
                            _o = _name_fallback.get(_it.get("name"))
                        if _o is None:
                            continue
                        _c = to_card(_o)
                        if _c["url"] and not any(c.get("url") == _c["url"]
                                                 for c in cards):
                            cards.append(_c)
            except Exception:
                pass

            # 🔴 show_table：表格由代码渲染，**直接给用户看**，不喂回模型。
            #    这样模型不用背 url、不用抄价格，也就不会抄错 ——
            #    用户要的正是「模型挑、代码排版」。
            if isinstance(result, str) and result.startswith("$$TABLE$$"):
                tables.append(result[len("$$TABLE$$"):])
                msgs.append({"role": "tool",
                             "content": "表格已生成，用户已看到。"
                                        "你在正文里不要再重复列这几台的价格和链接。",
                             "tool_name": name, "tool_call_id": _cid})
            # 🔴 2026-12-03：**装机单（台式机）—— 和表格同一个套路。**
            #
            #    用户实测：问「七八千的1T固态台式机」，模型在正文手写一大段
            #    「显卡 ¥2499、CPU ¥1210…」，前端拿不到结构化数据 →
            #    界面上没有任何表格/链接，而且 3 次里 1 次彻底失败。
            #
            #    build_pc 返回 $$PCBUILD$$+JSON，这里转成 pcBuilds 交给前端渲染，
            #    同时告诉模型"别再手写清单"（它看到结构化结果就不会重复）。
            elif isinstance(result, str) and result.startswith("$$PCBUILD$$"):
                try:
                    _pc = json.loads(result[len("$$PCBUILD$$"):])
                except Exception:
                    _pc = None
                if _pc and _pc.get("ok"):
                    pc_builds.append(_pc)
                    _tot = _pc.get("total") or 0
                    msgs.append({
                        "role": "tool",
                        "content": ("装机单已生成（合计 ¥%d），用户已经看到表格和链接。"
                                    "你在正文里**只需一两句话说清这套适合什么用途**，"
                                    "不要再逐条列配件和价格 —— 表格里已经有了。"
                                    % _tot),
                        "tool_name": name})
                else:
                    _w = "；".join((_pc or {}).get("warnings") or [])
                    msgs.append({"role": "tool",
                                 "content": "装机单没生成成功：%s。"
                                            "换一组配件序号再试一次。" % (_w or "参数不对"),
                                 "tool_name": name, "tool_call_id": _cid})
            elif name == "stats" and isinstance(result, str):
                # 🔴 2026-12-02：**统计结果留一份原文，出口时核对。**
                #
                #    实测「库里有哪些品牌」：
                #      工具返回「…荣耀 7 台、华为 6 台…」（完整）
                #      模型输出「…荣耀台、华为台…」（数字丢了）
                #    用户看到的是残缺的统计。
                #
                #    做法：模型转述时丢了数字 → 直接用工具原文。
                #    统计是纯数据，不需要模型加工。
                stats_src.append(result)
                msgs.append({"role": "tool", "content": str(result)[:8000],
                             "tool_name": name, "tool_call_id": _cid})
            else:
                # 🔴 2026-12-02：**工具返回后明确要求简洁。**
                #
                #    实测「9000元预算，打游戏」：
                #      search_models 返回 15 台后，模型写了一篇 727 字的清单
                #      （「这 15 台都是…前五台是：1. 天选7…2. …」），
                #      单轮 15.8 秒，整条请求 30 秒。
                #
                #    而 SYS 里明明写了「不要在正文里重复列清单」。
                #    模型不总听，所以在工具返回这一条消息上再提一次 ——
                #    这个位置离生成最近，比 SYS 里的远处规则有效。
                _tip = ("（提示）数据已给到。请用一两句话回答，"
                        "不要把这批机型再逐条列一遍 —— 用户要看清单会调表格。")
                msgs.append({"role": "tool",
                             "content": str(result)[:8000] + "\n\n" + _tip,
                             "tool_name": name, "tool_call_id": _cid})
        npred = NUM_PREDICT_LIST
    else:
        # 轮数用完还没收敛 → 要一次收尾回答
        #
        # 🔴 2026-12-01 用户反馈：最后一条回答直接吐出了
        #      <tool_call>
        #      {"name": "search_models", "arguments": {...}}
        #      </tool_call>
        #    根因：模型连查 4 个品牌，每轮都 tool_call，用完 4 轮后
        #    上下文里全是 tool_calls 的样板，它继续模仿那个格式，
        #    而这一轮没给它 tools，它就把调用**写成了文本**。
        #
        # 🔴🔴 2026-12-03 更正（用户实测「屏幕怎么样」又出现 DSML）：
        #
        #    上面那个修法只加了提示词，**没有给工具** ——
        #    模型想查「屏幕」却拿不到 tool 定义，就把调用写成了
        #    deepseek 的 DSML 文本，直接漏给了用户。
        #
        #    「叫它别调工具」+「不给工具」是自相矛盾的：
        #    模型判断需要查的时候，它必须有个出口。
        #
        #    正确做法：**这一轮照样给 tools**。
        #      · 它真调了 → 执行，然后把结果作为回答的基础
        #      · 它没调 → 直接拿 content 当回答
        #    两条路都不会把调用变成文本。
        try:
            msgs.append({"role": "user", "content":
                         "用上面已经查到的数据回答用户。"
                         "如果还缺关键数据，可以再调一次工具；"
                         "够用了就直接用自然的句子说结论。"})
            m = _chat_tools(msgs, tools=TOOLS, npred=NUM_PREDICT_LIST)
            _last_calls = m.get("tool_calls") or []
            reply = (m.get("content") or "").strip()
            # 它还想调工具 → 替它执行最后一次，把结果拼进回答
            if _last_calls and not reply:
                _extra = []
                for _c in _last_calls[:3]:
                    _fn = (_c.get("function") or {}).get("name") or ""
                    _ar = (_c.get("function") or {}).get("arguments") or {}
                    try:
                        _impl = TOOL_IMPL.get(_fn)
                        _res = _impl(**_ar) if _impl else ""
                    except Exception:
                        _res = ""
                    if _res and not _res.startswith("$$TABLE$$"):
                        _extra.append(str(_res)[:1200])
                if _extra:
                    # 让模型基于这批数据最后说一次
                    for _e in _extra:
                        msgs.append({"role": "tool", "content": _e,
                                     "tool_name": "search_models"})
                    # 🔴 2026-12-03：也给 tools（同上一处，防止想查却没出口吐 DSML）
                    msg2 = _chat_tools(
                        msgs + [{"role": "user", "content":
                                 "用上面这些数据回答用户。"}],
                        tools=TOOLS, npred=NUM_PREDICT_LIST)
                    reply = (msg2.get("content") or "").strip()
        except Exception as e:
            reply = "（模型调用失败：%s）" % str(e)[:80]

    # 出口兜底：清掉任何残留的伪工具调用 XML
    reply = _strip_tool_xml(reply)

    # 🔴🔴 2026-12-03：**最后一道硬闸 —— 含 DSML 标签的回答绝对不许发出去。**
    #
    #    用户实测：问「屏幕怎么样」时，回答里弹出
    #      <｜DSML｜ calls>
    #      <｜DSML｜ invoke name="search_models">
    #      <｜DSML｜ parameter name="budget">8000</｜DSML｜ parameter>
    #    （日志确认发生在 tools=0 的那一轮：模型没工具可用，
    #      就把调用写成了 DSML 文本）
    #
    #    _strip_tool_xml 正常能清掉，但实测有漏网的变体
    #    （标签跨行、参数值被截断、带 string="true" 属性等）。
    #    这里是**最后一道**，判据极端保守：只要文本里还残留
    #    「DSML」或全角竖线「｜」，就整段丢弃重来，绝不让用户看到。
    if reply and ("DSML" in reply or "｜" in reply):
        print("[agent_pure] 🔴 回答仍含 DSML 残留，整段丢弃：%r"
              % reply[:80], flush=True)
        reply = ""

    # 🔴 2026-12-02：**清掉泄漏的内部推理。**
    #
    #    实测「把所有机型列出来」，模型没调工具，直接输出
    #    「所以：问所有要先判是全库还是某品类。判据：…」
    #    —— 用户看不懂也不需要这些。
    #    提示词里写了不要输出思考过程，但 4B 模型不总听。
    if reply:
        _before = len(reply)
        _before_txt = reply
        _cleaned = _strip_reasoning(reply)
        if _cleaned != reply:
            print("[agent_pure] 清掉推理泄漏 %d → %d 字符"
                  % (_before, len(_cleaned)), flush=True)
            reply = _cleaned

    # 🔴 2026-12-02：**推理被清空 → 重新问一次，别直接兜底。**
    #
    #    实测「太贵了」模型陷入死循环（同一句重复 4 遍），
    #    被 _strip_reasoning 整段清空。
    #    这时候给「换个说法」是糊弄 —— 用户只是在说太贵了。
    #    重新问一次，并明确要求「一句话回答，不要解释判断过程」。
    #
    # ⚠️ 但如果原文是**死循环式重复**（≥40% 行重复），重问也大概率还是循环，
    #    白白多花 8 秒。这种情况跳过重问，直接给默认回答。
    _was_loop = False
    if not reply:
        _ls = [x.strip() for x in locals().get("_before_txt", "").split("\n")
               if x.strip()]
        if len(_ls) >= 4 and len(set(_ls)) <= len(_ls) * 0.6:
            _was_loop = True
            print("[agent_pure] 检测到死循环式输出，跳过重问", flush=True)
    if not reply and not tables and not _was_loop:
        # 重试两次：模型不稳定，一次可能还是空话或又跑偏。
        #
        # 🔴🔴 2026-12-03 修正（用户实测又见 DSML）：
        #
        #    原写法有两个错：
        #      ① 用 `_retry`（只保留 system + user）重新开一个干净对话，
        #         把**已经查到的工具结果全丢了** —— 模型不知道数据在哪，
        #         只能重新查
        #      ② 同时又 `tools=None` —— 想查却没工具
        #    两者叠加，模型只能把调用写成 DSML 文本吐出来。
        #
        #    实测日志（问「七八千的1T固态的台式机」）：
        #      轮1 list_parts × 4 → 轮2 × 5 → 轮3 空
        #      → 重问(1) 吐出 <｜DSML｜ calls> → 重问(2) 还是 DSML
        #      → 8.7 秒得到一句空回答
        #
        #    正确做法：**沿用完整的 msgs（含工具结果），并继续给 tools**。
        #    它要是还想查就让它查，查完自然会说；不想查就直接说。
        for _try in range(2):
            try:
                print("[agent_pure] 回答被清空，重问（第 %d 次）" % (_try + 1),
                      flush=True)
                _msgs2 = list(msgs)
                _msgs2.append({"role": "user", "content":
                               "刚才没给出回答。用上面已经查到的数据，"
                               "直接回答用户的问题（一两句话即可）。"
                               "如果数据不够，可以再调一次工具。"})
                _m = _chat_tools(_msgs2, tools=TOOLS,
                                 npred=NUM_PREDICT_LIST)
                _txt = (_m.get("content") or "").strip()

                # 它又调了工具 → 执行一次，再让它基于结果说
                _tc2 = _m.get("tool_calls") or []
                if not _txt and _tc2:
                    _buf = []
                    for _c in _tc2[:3]:
                        _fn = (_c.get("function") or {}).get("name") or ""
                        _ar = (_c.get("function") or {}).get("arguments") or {}
                        try:
                            _impl = TOOL_IMPL.get(_fn)
                            _res = _impl(**_ar) if _impl else ""
                        except Exception:
                            _res = ""

                        # 🔴🔴 2026-12-03：**重问路径也要认 $$PCBUILD$$。**
                        #
                        #    实测日志：重问第 1 次模型确实调了 build_pc，
                        #    但这里把返回值当普通文本塞进 _buf（还截断到 1500
                        #    字符），结果装机单丢了 —— 然后又触发重问第 2 次，
                        #    最后只能靠代码兜底。
                        #
                        #    修法：识别 $$PCBUILD$$ 前缀，直接入库，不喂模型。
                        if isinstance(_res, str) and _res.startswith("$$PCBUILD$$"):
                            try:
                                _pcd = json.loads(_res[len("$$PCBUILD$$"):])
                                if _pcd.get("ok"):
                                    pc_builds.append(_pcd)
                                    print("[agent_pure] 重问路径收到装机单：%d 件 ¥%s"
                                          % (len(_pcd.get("parts") or []),
                                             _pcd.get("total")), flush=True)
                            except Exception:
                                pass
                            continue     # 已入库，不用再喂模型

                        if _res and not str(_res).startswith("$$TABLE$$"):
                            _buf.append(str(_res)[:1500])
                    if _buf:
                        for _b in _buf:
                            _msgs2.append({"role": "tool", "content": _b,
                                           "tool_name": "search_models"})
                        # 🔴 2026-12-03：**也给 tools。**
                        #    给 None 的话，模型想补查就没出口 → 会吐 DSML 文本。
                        #    用户要求「给模型完全权限」，那就让它随时能查。
                        _m3 = _chat_tools(
                            _msgs2 + [{"role": "user", "content":
                                       "用上面这些数据回答用户。"}],
                            tools=TOOLS, npred=NUM_PREDICT_LIST)
                        _txt = (_m3.get("content") or "").strip()

                if not _txt:
                    continue
                _txt = _strip_tool_xml(_txt)     # 🔴 先清 DSML 再判断
                _txt = _strip_reasoning(_txt)
                # 空话（「好的，我会…」）当作没答出来，再试一次
                if not _txt or re.fullmatch(
                        r"(好的|明白了|收到)[，,。].{0,24}", _txt):
                    continue
                reply = _txt
                break
            except Exception as _e:                          # noqa: BLE001
                print("[agent_pure] 重问失败：%r" % (_e,), flush=True)

    # 🔴 2026-12-02：**重问也没答出来 → 给一句有信息量的默认回答。**
    #
    #    实测「太贵了」：模型死循环 → 清空 → 重问两次都没结果
    #    → 走兜底「换个说法」→ 用户等了 14 秒得到一句废话。
    #
    #    这类**情绪表达/含糊话**（太贵了/再便宜点/不合适）有明确的合理回应：
    #    问预算区间。与其空转 14 秒，不如直接问。
    if not reply and not tables:
        _s = str(user_text or "")
        if re.search(r"太贵|贵了|便宜|降价|预算不够|超预算", _s):
            reply = ("想要什么价位？给个预算区间（比如 5000 左右、"
                     "6000 以内），我按这个重新找。")
        elif re.search(r"不合适|不喜欢|不要这个|换一个|换台", _s):
            reply = "想要什么样的？说个方向（更轻、更便宜、性能更强），我换一批。"
        elif re.search(r"^(你好|hi|hello|在吗)", _s.strip(), re.I):
            reply = "你好，想找什么电脑？说预算和用途就行。"

    # 🔴 2026-12-02：**推荐了机型但没出表格 → 代码补一个。**
    #
    #    实测「预算6000，轻薄本，办公用」：
    #      模型只调了 search_models，然后在正文里用文字推荐
    #      （「推荐联想小新 Pro 16 和灵越 14 Plus…」）
    #      没有调 show_table → cards 为空 → 前端拿不到结构化数据
    #      → 用户看到一段文字，没有卡片，也点不了对比。
    #
    #    回答本身没错，但**用户要的是能看能点的机型清单**。
    #    代码层兜住：正文里提到了机型、但没出表格 → 用代码渲染一个。
    if not tables and cards:
        try:
            _objs = []
            for _c in cards:
                for _o in build_index()["pool"]:
                    if (o_url := (_o.get("url") or "")).rstrip("/") == \
                            (_c.get("url") or "").rstrip("/") and o_url:
                        _objs.append(_o)
                        break
            if _objs:
                tables.append(
                    __import__("pure_tools").render_table_by_obj(_objs))
                print("[agent_pure] 模型没出表格，代码补渲染 %d 台"
                      % len(_objs), flush=True)
        except Exception:
            pass

    # 🔴 2026-12-02：**统计类回答，模型丢了数字就用工具原文。**
    #
    #    实测「库里有哪些品牌」：
    #      工具返回「…荣耀 7 台、华为 6 台…」（完整）
    #      模型输出「…荣耀台、华为台…」（数字丢了）
    #    用户看到残缺统计，而这是纯数据，不需要模型加工。
    if stats_src and reply:
        # 判断标准：工具原文里的「品牌 N 台」在回答里是否都带数字
        _lost = 0
        _total = 0
        for src in stats_src:
            for m in re.finditer(r"([\u4e00-\u9fffA-Za-z]{2,10})\s+(\d+)\s*台",
                                 src):
                _total += 1
                _name, _num = m.group(1), m.group(2)
                # 回答里这个名字后面没跟数字 → 算丢
                if not re.search(re.escape(_name) + r"\s*\d", reply):
                    _lost += 1
        # ⚠️ 阈值放到 1：统计数字丢一个也是错的。
        #    「全库 227 台」这种汇总行不算（它在原文里也是唯一值），
        #    所以只在 _lost >= 1 且 _total >= 3 时替换。
        if _total >= 3 and _lost >= 1:
            print("[agent_pure] 统计回答丢了 %d/%d 个数字，改用工具原文"
                  % (_lost, _total), flush=True)
            reply = "\n".join(stats_src)

    # 表格在前，模型的说明在后（用户先看到货，再看话）
    if tables:
        # 🔴 2026-12-01：**模型常常在表格后面把同样的机型再列一遍。**
        #
        #    实测「1万以内有哪些游戏本」：
        #      表格 5 台（5 个链接）
        #      + 模型正文又列了同样 5 台（5 个链接）
        #      → 回答里 10 个链接、只有 5 个唯一值
        #      → 用户看到一份表格 + 一份重复的清单
        #
        #    SYS 里写了「不要在正文里重复列价格和链接」，但模型不总听。
        #    代码层兜住：正文里如果出现表格已有的链接，把那一段删掉。
        _tbl_urls = set()
        for _t in tables:
            _tbl_urls |= set(re.findall(r"\]\((https?://[^)]+)\)", _t))
        if _tbl_urls and reply.strip():
            _kept = []
            for _line in reply.split("\n"):
                _lu = set(re.findall(r"\]\((https?://[^)]+)\)", _line))
                # 这一行引用了表格里已有的机型 → 丢掉
                if _lu and _lu & _tbl_urls:
                    continue
                _kept.append(_line)
            _new = "\n".join(_kept).strip()
            # 删太狠（几乎全没了）就别删，保留原样
            if _new and len(_new) > 20:
                reply = _new
            elif not _new:
                reply = ""
        reply = ("\n\n".join(tables) +
                 (("\n\n" + reply) if reply.strip() else ""))
    if not reply:
        # 🔴 2026-12-02：**推理被清空 → 说明模型压根没答用户。**
        #
        #    实测「把所有机型列出来」：模型输出一整段自我推理，
        #    被 _strip_reasoning 清空后变成空回答。
        #    这时候给一句兜底话术是糊弄 —— 用户问的是清单。
        #
        #    如果这轮压根没调工具，就替它查一次（统计类/清单类）。
        #    宁可多查一次，也不要回「换个说法」。
        if not used and _looks_statistical(user_text):
            try:
                _r = __import__("pure_tools").t_search_models(limit=10)
                _j = json.loads(_r)
                if _j.get("items"):
                    print("[agent_pure] 回答被清空且没查数据，代为查询一次",
                          flush=True)
                    _objs = []
                    _by_name = {display_name(o): o
                                for o in build_index()["pool"]}
                    for _it in _j["items"][:10]:
                        _o = _by_name.get(_it.get("name"))
                        if _o is not None:
                            _objs.append(_o)
                            _c = to_card(_o)
                            if _c["url"] and not any(
                                    c.get("url") == _c["url"]
                                    for c in cards):
                                cards.append(_c)
                    if _objs:
                        tables.append(
                            __import__("pure_tools").render_table_by_obj(
                                _objs))
                        reply = ("库里一共 %d 台，前 %d 台如下。"
                                 % (_j.get("total", 0), len(_objs)))
            except Exception as _e:                          # noqa: BLE001
                print("[agent_pure] 代查失败：%r" % (_e,), flush=True)
    # ⚠️ 注意：这里**先不**给兜底话术，等下面装机单兜底跑完再判断。
    #    原来是 `if not reply: reply = "这个我没查到…"` 放在前面，
    #    结果台式机明明组装出了装机单，正文却还挂着「没查到」——
    #    用户看到的就是「没查到」+ 一张表，自相矛盾。

    # 🔴🔴 2026-12-03：**兜底话术不能滥用。**
    #
    #    实测「换个别的」偶发返回「这个我没查到，换个说法或者告诉我更多条件？」
    #    但它其实调了 search_models、拿到了 15 台 —— 只是没组织成话。
    #    说「没查到」是谎报。
    #
    #    判据：
    #      · 有卡片/表格/装机单  → 活儿干完了，用配套说明
    #      · 调过工具但没产出    → 说明工具查到了但没组织，给个基于数据的话
    #      · 压根没调工具        → 才是真的"没查到"
    if not reply and not pc_builds and not cards and not tables:
        _tried = [u.get("tool") for u in used if u.get("tool")]
        if _tried:
            # 查过数据但没组织成话 → 别谎报"没查到"
            reply = ("我查了库里的数据，但这次没整理清楚 —— "
                     "你把条件再说具体一点（预算多少、主要干什么用），"
                     "我按那个重新筛一遍。")
        else:
            reply = "这个我没查到，换个说法或者告诉我更多条件？"
    elif not reply and pc_builds:
        reply = "装机单在下面，可以点开看具体型号和价格。"

    # ── 槽位：从**模型实际传的工具参数**回写（比正则猜准得多）──
    nk = dict(kn)
    for u in used:
        a = u.get("args") or {}
        # 🔴🔴 2026-12-03：**list_parts 的 budget 不是用户预算，不能回写成槽位。**
        #
        #    实测事故（用户截图「预算 ¥900」）：
        #      用户说「七八千的台式机」→ 模型调 list_parts(kind=cpu, budget=1500)
        #      那个 1500 是"CPU 这一类的价位上限"，不是用户的整机预算。
        #      槽位回写成 budget=1500 后，前端「读到的条件」显示「预算 ¥1500」，
        #      用户看到就懵了 —— 我明明说的是七八千。
        #
        #    判据：只有 search_models 的 budget 才代表整机预算。
        #          list_parts 的 budget 是单类配件上限，语义完全不同。
        if a.get("budget") and u.get("tool") != "list_parts":
            try:
                nk["budget"] = int(a["budget"])
            except (TypeError, ValueError):
                pass
        if a.get("cat") in ("thin", "gaming"):
            nk["cat"] = a["cat"]
        if a.get("keyword"):
            kw = str(a["keyword"]).strip()
            # 只有确实是库里品牌时才记 brand（keyword 也可能是型号/显卡）
            try:
                if kw in build_index()["brand"]:
                    nk["brand"] = kw
            except Exception:
                pass
        if u.get("tool") == "list_parts" and a.get("kind"):
            nk["part"] = a["kind"]

    # 🔴 2026-12-01：**槽位只认模型传的工具参数**，不再用正则兜底。
    #    原来这里会调 extract() 再猜一遍用户说了什么。
    #    那是词表架构的残留：模型自己知道它查了什么，
    #    正则再猜一遍只会跟模型打架（比如模型传 keyword=None 表示"不限"，
    #    正则硬塞一个 brand 进去，下一轮就串了）。
    #    用户要的是「模型理解、代码照办」，这里就不该有第二个大脑。

    # ── 记 focus：回答里最靠前的机型 ──
    try:
        _best = None
        for o in build_index()["pool"]:
            nm = o.get("name") or ""
            if len(nm) < 6:
                continue
            _pos = (reply or "").find(nm)
            if _pos < 0:
                _short = re.sub(r"[（(][^)）]*[)）]", "", nm).strip()
                if len(_short) >= 6:
                    _pos = (reply or "").find(_short)
            if _pos >= 0 and (_best is None or _pos < _best[0]):
                _best = (_pos, o)
        if _best:
            nk["_lastFocus"] = _best[1].get("id")
    except Exception:
        pass

    # 🔴🔴 2026-12-03：**最后一道保险 —— 出口前再查一次 DSML。**
    #
    #    为什么在这里还要查一次：
    #      上面虽然清过，但实测仍有偶发漏网（同一句问法有时干净有时带标签）。
    #      deepseek 在"一次要调多个工具"时会把调用写成 DSML 混进正文，
    #      而不一定每次都触发上面的清理分支。
    #
    #    这里判据极端简单：只要「DSML」或全角竖线「｜」还在，就整段丢弃。
    #    宁可给一句追问，也不让用户看到尖括号 —— 这是答辩现场的脸面。
    if reply and ("DSML" in reply or "｜" in reply):
        print("[agent_pure] 🔴 出口拦截 DSML 残留，已丢弃", flush=True)
        reply = ""

    # 丢了之后至少给一句有用的话，不留空
    if not reply and not cards and not tables:
        reply = ("这台的信息我这边没取全，可以说具体一点吗？"
                 "比如「预算多少、主要干什么用」，我按这个再找一次。")

    # 🔴🔴 2026-12-03：**把这一轮推荐出去的机型记进 seen。**
    #
    #    实测事故：同一 session 连问
    #      「5000以内的游戏本」→ 机械革命无界15X Pro
    #      「换一台」          → 机械革命无界15X Pro  ← 同一台
    #      「再换一台」        → 机械革命无界15X Pro  ← 还是同一台
    #
    #    根因：seen 在整条链路上只被传递，从没有人往里累积 ——
    #      server 从请求拿 → answer 原样返回 → server 原样投影
    #    于是前端 seen 永远是空，下一轮传回来还是空，
    #    模型不知道「哪些已经给用户看过了」。
    #
    #    这里在出口把实际推荐出去的（卡片 / 表格 / focus）并进去，
    #    去重 + 只留最近 30 个，避免 known 无限膨胀。
    _seen_new = list(seen or [])
    _seen_set = {str(x) for x in _seen_new}
    try:
        for _c in cards:
            _u = _c.get("url") or ""
            _nm = _c.get("name") or ""
            _key = _u or _nm
            if _key and _key not in _seen_set:
                _seen_set.add(_key)
                _seen_new.append(_key)
        for _tb in tables:
            # 表格里是 markdown，取不出 id；靠 focus 兜
            pass
        _fid = nk.get("_lastFocus")
        if _fid and str(_fid) not in _seen_set:
            _seen_set.add(str(_fid))
            _seen_new.append(str(_fid))
    except Exception:
        pass
    _seen_new = _seen_new[-30:]

    return {
        "stage": "pure", "slots": dict(nk), "known": nk,
        "reply": linkify(reply), "focus": nk.get("_lastFocus"),
        "focusName": None, "asked": list(asked or []),
        "seen": _seen_new, "questions": [], "warnings": [],
        "outside_products": [], "untraceable_numbers": [],
        "fabricated_words": [], "direct": False,
        "tools_used": used,
        "cards": cards,
        # 🔴 2026-12-03：台式机装机单（模型调 build_pc 时才有）
        "pcBuilds": pc_builds,
        # 工具循环跑了几轮、发出几个工具（0 = 没给模型工具，正常应该等于 len(TOOLS)）
        "tool_rounds": _rounds_done,
        "tools_offered": len(TOOLS),
        "ms": int((time.time() - t0) * 1000),
    }
