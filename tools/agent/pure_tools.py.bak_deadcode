# -*- coding: utf-8 -*-
"""工具层：给模型用的查询工具。

🔴🔴 2026-12-01 架构回调（用户纠正）：

  用户原话：
    「为什么还是看词表？模型不能去理解吗」

  查证结果：
    · 模型 route-v10-q8 声明的能力是 capabilities=['tools','completion']
    · 实测给它对话历史后，它能把
        「告诉我前五台」→ search_models(keyword=联想, budget=8000, limit=5)
        「这几台有什么短板」→ search_models(keyword=联想, budget=8000)
        「第二台和第三台比一下」→ 直接答出第二台是拯救者R9000P
      **全部理解正确**，而正则词表永远补不全（前五台/这几台/头三个…）。

  所以架构改回 63f2dc9 的设计：
    模型读对话历史 → 自己决定查什么 → 调工具
    代码只做两件事：① 执行查询 ② 把结果格式化成模型能读的样子
    **不判断意图、不枚举指代词、不决定模型该说什么。**

  这正是用户一直强调的：
    「代码能够快速把**模型挑选的内容**给格式化，
      而不是准备好一个死的表格给列出来」
    「数据都打过标签了，加快查找可以用脚本辅助」

本文件只放工具（纯数据操作，不涉及任何意图判断）。
"""
import json
import os
import re
import threading

import agent_pure as AP
# ⚠️ 重量必须走 core.effective_weight()，不能裸读 weightKg ——
#    库里有「文本里写了重量但字段为空」的机型（实测 6 台）。
#    test_weight 的 W8 专抓这个（判据漂移的结构性检查）。
import core

# 🔴 2026-12-01：**"最近一次搜索结果"要跟着会话走，不能是全局、也不能只跟线程。**
#
#    踩过两次坑：
#      ① 模块级全局 `_LAST = {}`：两个用户同时聊会互相串。
#         实测轮2 用 show_table(n=[1..5]) 拿到的是别的搜索结果
#         （用户上一轮在说 ¥7999 的小新Pro14，这轮表格里是 ¥3399 的天逸300）。
#      ② 改成 threading.local：同一请求内没问题，但**跨请求就丢了** ——
#         服务是 ThreadingHTTPServer，每个 HTTP 请求一个新线程，
#         而「前五台」是下一轮才问的，那时线程早换了。
#
#    正解：按**用户 uid** 存。同一个人跨轮共享，不同人互不干扰。
#    uid 由 server.py 在每轮开始前调 set_session(uid) 设置。
_STATE = {}
_STATE_LOCK = threading.Lock()
_session = threading.local()


def set_session(uid):
    """每轮对话开始时由 server.py 调用，标明这一轮属于哪个用户。"""
    _session.uid = (uid or "anon")


def _uid():
    return getattr(_session, "uid", None) or "anon"


def _last_items():
    with _STATE_LOCK:
        return list((_STATE.get(_uid()) or {}).get("items") or [])


def get_last_items_snapshot():
    """上一轮 search_models 的完整对象列表（公开接口）。

    🔴 2026-12-03：agent_pure 收集 cards 时要用它 —— 按**位置/ID** 匹配，
    不能按名字（库里有同名不同价的机型，按名字会串到贵的那台）。
    """
    return _last_items()


def _set_last_items(items):
    with _STATE_LOCK:
        cur = _STATE.setdefault(_uid(), {})
        cur["items"] = items


def get_last_picked():
    """本轮 show_table 挑中的机型（给 agent_pure 收集结构化 cards 用）。

    ⚠️ 同样按 uid 存，不能是模块级全局 —— 两个用户同时聊会互相串。
    """
    with _STATE_LOCK:
        return list((_STATE.get(_uid()) or {}).get("picked") or [])


def _set_last_picked(items):
    with _STATE_LOCK:
        cur = _STATE.setdefault(_uid(), {})
        cur["picked"] = list(items or [])


# ══════════════════════════════════════════════════════════════════
# 工具定义（给模型看的 schema）
# ══════════════════════════════════════════════════════════════════

TOOLS = [
    {"type": "function", "function": {
        "name": "search_models",
        "description": (
            "在机型库里搜索笔记本。可按品牌/型号关键词、预算上限、品类筛选。"
            "库里全是笔记本（thin=轻薄本 gaming=游戏本），台式机是拼装配件、不在这里。"
            "用户说「前五台」「这几台」时，用上一轮定的条件来搜（比如品牌、预算）。"
        ),
        "parameters": {"type": "object", "properties": {
            "keyword": {"type": "string",
                        "description": "品牌或型号片段：联想 / 拯救者 / 小新 / RTX5060。不限定就不传"},
            "budget": {"type": "integer",
                       "description": "预算上限（元）。用户说「8000左右」「预算八千」就传 8000。没提就不传"},
            "cat": {"type": "string", "enum": ["thin", "gaming"],
                    "description": "品类。不确定就不传"},
            "limit": {"type": "integer",
                      "description": "最多返回几台，默认 15。用户说「前五台」就传 5"},
            "with_review": {"type": "boolean",
                            "description": "true 时每台附上规格推导的优缺点（用户问优缺点/怎么样时传）"},
            "max_weight": {"type": "number",
                           "description": "重量上限（kg）。用户说「1.5kg以内」「要轻的」「别超1.3kg」就传 1.5 / 1.3。没提就不传"},
            "exclude": {"type": "array", "items": {"type": "string"},
                        "description": "排除项，如 ['amd'] ['intel'] ['nvidia'] 或品牌名 '联想'。"
                                       "用户说「不要amd」「不要联想」时传"},
        }}}},
    {"type": "function", "function": {
        "name": "get_model",
        "description": "取某台机型的完整参数（配置/屏幕/重量/接口/优缺点/质保/链接）。问某台细节时用。",
        "parameters": {"type": "object", "properties": {
            "name": {"type": "string",
                     "description": "机型名称或片段，如「小新Pro14」「拯救者R9000P」"},
        }, "required": ["name"]}}},
    {"type": "function", "function": {
        "name": "stats",
        "description": "统计全库。例如「库里有哪些显卡」「联想有多少台」「平均价格」「32G 的有几台」「最轻的是哪个」「多重」。",
        "parameters": {"type": "object", "properties": {
            "field": {"type": "string",
                      "enum": ["gpu", "cpu", "brand", "cat", "price", "weight"],
                      "description": "要统计的字段。weight=重量（含最轻的是哪台）"},
            "keyword": {"type": "string", "description": "额外关键词过滤，如 RTX5060"},
        }}, "required": ["field"]}},
    {"type": "function", "function": {
        "name": "show_table",
        "description": (
            "把挑好的几台渲染成表格给用户看（价格和链接程序会填）。"
            "要列清单、对比、列举时用。"
        ),
        "parameters": {"type": "object", "properties": {
            "n": {"type": "array", "items": {"type": "integer"},
                  "description": "序号列表，来自 search_models 返回的 n（如 [1,3,5]）"},
            "ids": {"type": "array", "items": {"type": "string"},
                    "description": "也可以用机型 id 或名字，二选一"},
            "with_review": {"type": "boolean",
                            "description": "true 时表格带好处/短板两列"},
        }}}},
    {"type": "function", "function": {
        "name": "build_pc",
        "description": (
            "生成台式机装机单。这是台式机场景唯一能让用户看到结果的方式。\n"
            "\n"
            "**它做什么**：你传「每类配件选第几个」，它从库里取出真实的名称、"
            "价格、商品链接，算好合计，渲染成一张带链接的表格给用户看。\n"
            "\n"
            "**必须在什么时候调**：只要用户在问台式机/组装机/自己配一台，"
            "你看过配件之后就要调它。**不调它，用户界面上什么都不显示**。\n"
            "\n"
            "**picks 怎么填**：值是 list_parts 返回里的 `n` 字段。\n"
            "例：list_parts(gpu) 返回 n=1 RX6500XT ¥1599、n=5 RTX5060 ¥2499，\n"
            "    你想选 RTX5060 就写 picks={\"gpu\": 5}。\n"
            "\n"
            "**完整例子**（预算 7000 打游戏）：\n"
            "  build_pc(picks={\"gpu\":5, \"cpu\":1, \"motherboard\":1,\n"
            "                 \"ram\":2, \"ssd\":8, \"psu\":1,\n"
            "                 \"case\":1, \"cooler\":1})\n"
            "\n"
            "**绝对不要在正文里手写装机单**。手写的没有合计价格、没有可点链接，"
            "用户没法照着买，界面上也看不到表格。"),
        "parameters": {"type": "object", "properties": {
            "picks": {"type": "object",
                      "description": (
                          "配件类别 → list_parts 返回的 n 值（从 1 开始的序号）。"
                          "可用的键：cpu / gpu / motherboard / ram / ssd / "
                          "cooler / psu / case。"
                          "没配的类别可以不传。"),
                      "additionalProperties": {"type": "integer"}},
        }, "required": ["picks"]}}},
    {"type": "function", "function": {
        "name": "list_parts",
        "description": (
            "列出某一类台式机配件（CPU/显卡/主板/内存/固态/电源/机箱/散热），"
            "按价格从低到高，带序号 n。\n"
            "\n"
            "**它只是「看货」**，不生成装机单。看完挑好序号后，"
            "要用 build_pc 出单，用户才看得到结果。\n"
            "\n"
            "**一次查一类**。需要几类就调几次（查显卡、查 CPU、查固态…），"
            "这是正常的。但同一类不要重复查 —— 第一次就调大 limit 看够。"),
        "parameters": {"type": "object", "properties": {
            "kind": {"type": "string",
                     "enum": ["all", "gpu", "cpu", "ram", "ssd", "storage",
                              "motherboard", "psu", "case", "cooler"],
                     "description": (
                         "配件类别。**一次看全套就传 all**（推荐，"
                         "比分开查 7 次省事得多，也不会卡）。"
                         "单独查：显卡=gpu CPU=cpu 内存=ram 固态=ssd "
                         "主板=motherboard 电源=psu 机箱=case 散热=cooler")},
            "budget": {"type": "integer",
                       "description": "这个配件类型的总预算上限（元）。没提就不传"},
            "limit": {"type": "integer",
                       "description": ("返回几个，默认 8，最多 40。"
                                      "想多看点就一次调大，不要重复查同一类。")},
        }, "required": ["kind"]}}},
]


# ══════════════════════════════════════════════════════════════════
# 工具实现（纯数据，不猜意图）
# ══════════════════════════════════════════════════════════════════

def _fmt_one(o, with_review=False):
    """一台机器 → 给模型看的一行（含链接）。"""
    bits = [o.get("name") or ""]
    if o.get("price"):
        bits.append("¥%g" % o["price"])
    if AP.CAT_CN.get(o.get("cat") or ""):
        bits.append(AP.CAT_CN[o["cat"]])
    if o.get("spec"):
        bits.append(str(o["spec"])[:60])
    # 2026-12-04：补模型需要的硬参数 —— 之前只有 spec 摘要，
    # 用户问「续航怎么样」时模型答「库里查不到」，实际 91% 机型有电池容量。
    _bw = o.get("batteryWh")
    if _bw:
        bits.append("电池%gWh" % _bw)
    _w = core.effective_weight(o)
    if _w:
        bits.append("%gkg" % _w)
    if o.get("url"):
        bits.append(o["url"])
    line = " | ".join(bits)
    if with_review:
        # 🔴 2026-12-03：走实时计算（core._fresh_notes），不读旧缓存 ——
        #    缓存里有「未查到能效备案」等已废弃的条目。
        dn = core._fresh_notes(o)
        ps = [str(x.get("text")) for x in dn
              if x.get("kind") == "pro" and x.get("text")]
        cs = [str(x.get("text")) for x in dn
              if x.get("kind") == "con" and x.get("text")]
        if ps:
            line += "\n    好处：" + "；".join(ps)[:160]
        if cs:
            line += "\n    短板：" + "；".join(cs)[:160]
        if o.get("warrantyYears"):
            line += "\n    质保：%s 年" % o["warrantyYears"]
    return line


def _parse_budget(v):
    """把模型可能传的预算写法归一成整数。解析不了返回 None。

    🔴 2026-12-02：实测模型会传这些形态：
        9000 / '9000' / '9000元' / '9000块' / '¥9000' / '8千' / '八千' / '1万'
    原来只认 int(v)，其余全被静默忽略 → 变成"不限预算"
    → 推荐的机器全超预算，而模型还以为按预算筛过了。
    """
    if v is None or v == "":
        return None
    if isinstance(v, (int, float)):
        return int(v)
    s = str(v).strip().lower()
    if not s:
        return None
    # 去掉货币符号和单位
    s = re.sub(r"[¥￥,，\s]|元|块|rmb|cny|左右|以内|以下|上下", "", s)
    # 「一万二」「1万2」这类
    m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*万\s*(\d+)?", s)
    if m:
        base = float(m.group(1)) * 10000
        if m.group(2):
            base += float(m.group(2)) * 1000
        return int(base)
    m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*万", s)
    if m:
        return int(float(m.group(1)) * 10000)
    # 「8千」「八千」
    m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*千", s)
    if m:
        return int(float(m.group(1)) * 1000)
    # 纯数字
    m = re.fullmatch(r"-?\d+(?:\.\d+)?", s)
    if m:
        return int(float(s))
    # 中文数字（简单支持到万）
    _CN = {"零": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5,
           "六": 6, "七": 7, "八": 8, "九": 9}
    m = re.fullmatch(r"([一二两三四五六七八九])千", s)
    if m:
        return _CN[m.group(1)] * 1000
    m = re.fullmatch(r"([一二两三四五六七八九])万", s)
    if m:
        return _CN[m.group(1)] * 10000
    return None


def t_search_models(keyword=None, budget=None, cat=None, limit=15,
                    with_review=False, exclude=None, max_weight=None):
    """搜机型。纯筛选，不判断"用户想干嘛"。

    🔴 2026-12-02：**新增 max_weight（重量上限，kg）。**
       实测「有没有1kg以下的」：模型调了 search_models，
       但工具没有重量参数 → 它只能凭印象答
       「库里没有重量小于 1kg 的，最轻的是 1.1kg」
       —— 而库里实际有 0.80kg 的华为 MateBook Pro S。
       重量是笔记本选购的核心维度（193 台有数据、64 台 ≤1.5kg），
       工具不支持就只能靠模型瞎猜。

    🔴🔴 2026-12-01 重构（用户：「要考虑本质，而不是见一个修一个」）

    本质是一个四步结构，所有这类 bug 都长这样：
      ① 模型传的参数是「自然语言碎片」，语义模糊
            keyword='游戏本' / '好一点的显卡' / '大内存'
      ② 工具按精确规则过滤 → 结果被意外收窄
            '游戏本' 子串匹配 → 全库只剩 1 台
      ③ 工具**不告诉模型砍掉了什么**
            返回 {total: 1}，模型以为库里就 1 台
      ④ 模型基于错误基数下结论
            「荣耀猎人是唯一一台符合预算的，其他都超了」

    **关键在 ③。** 修法不是给每个词加白名单（那样永远补不完），
    而是让工具对自己的过滤诚实：

      · 每步过滤记录 before/after → 返回 dropped_by
      · keyword 匹配不到任何机型 → **忽略它并告知**（不返回 0 台）
      · 返回里带 before_filters / warnings

    模型看到 before_filters=227、warning="关键词已忽略"，
    就不会说"库里没有"。

    ## 其它历史说明

    支持 exclude（不要amd / 不要联想）。
    返回短序号 n（1,2,3…），模型挑完说 show_table(n=[1,3,5])，
    不用回传长 id —— 省 token 且不会抄错。
    """
    AP.build_index()
    pool = AP.build_index()["pool"]

    dropped = {}          # 每个条件砍掉了多少台
    warnings = []         # 工具对被忽略/失效参数的自述
    n_before = len(pool)
    hit = pool

    # ── 品类 ──
    # 🔴 2026-12-02：**模型会传中文或大写**（'游戏本' / 'GAMING'）。
    #    原来只认 'thin'/'gaming' 两个小写英文串，
    #    传中文就被静默忽略 → 结果里混进轻薄本。
    #    这里做归一化，别让「值传对了但格式不同」变成静默失效。
    _CAT_ALIAS = {
        "gaming": "gaming", "game": "gaming", "游戏本": "gaming",
        "游戏": "gaming", "电竞": "gaming",
        "thin": "thin", "轻薄本": "thin", "轻薄": "thin",
        "办公本": "thin", "商务本": "thin",
    }
    _cat = _CAT_ALIAS.get(str(cat or "").strip().lower())
    if _cat:
        before = len(hit)
        hit = [o for o in hit if (o.get("cat") or "") == _cat]
        if len(hit) < before:
            dropped["cat"] = before - len(hit)
    elif cat:
        warnings.append("cat「%s」不是可识别的品类，已忽略"
                        "（只能是 gaming/thin）" % cat)

    # ── 预算 ──
    # 🔴 2026-12-02：**budget 允许带单位和中文数字。**
    #    实测模型传 '9000元' / '八千' 都会被静默忽略，
    #    结果变成"不限预算"，推荐的机器全超预算。
    #    另外负数要忽略（budget=-100 会返回 0 台，等于把库清空）。
    _b = _parse_budget(budget)
    if _b is not None:
        if _b < 0:
            warnings.append("budget「%s」是负数，已忽略" % budget)
        elif _b == 0:
            # ⚠️ budget=0 视为「没给预算」。
            #    真实场景里没人要 0 元的电脑；这个值通常是
            #    模型传了空/占位值。按 0 过滤会把库清空，
            #    模型就会答「库里没有符合的」，属于静默错误。
            warnings.append("budget=0 视为未给预算，已忽略")
        else:
            before = len(hit)
            hit = [o for o in hit if (o.get("price") or 9e9) <= _b]
            if len(hit) < before:
                dropped["budget"] = before - len(hit)
    elif budget not in (None, ""):
        warnings.append("budget「%s」不是数字，已忽略" % budget)

    # ── 关键词 ──
    kw = str(keyword or "").strip()
    if kw:
        # 🔴 2026-12-02：**品类词填进 keyword 时，转成 cat，而不是忽略。**
        #
        #    实测「库里游戏本有多少台」：
        #      模型传 stats(keyword='gaming')
        #      → 被当成"品类词，已忽略"
        #      → 退回全库统计 227 台，还带一条 warning 给用户看
        #      而用户问的是游戏本，正确答案是 117 台。
        #
        #    模型想表达的没错（它要游戏本），只是填错了参数。
        #    忽略 = 把它的意图丢了。正确做法是**转成 cat**。
        _CAT_OF_WORD = {
            "游戏本": "gaming", "电竞": "gaming", "gaming": "gaming",
            "game": "gaming",
            "轻薄本": "thin", "轻薄": "thin", "办公本": "thin",
            "商务本": "thin", "thin": "thin",
        }
        _as_cat = _CAT_OF_WORD.get(kw.lower().replace(" ", ""))
        if _as_cat:
            if not cat:
                # ⚠️ 品类过滤已经在前面跑过了，所以这里要**重新应用一次**。
                #    直接改 cat 变量没用（那段代码已经执行完）。
                before = len(hit)
                hit = [o for o in hit if (o.get("cat") or "") == _as_cat]
                if len(hit) < before:
                    dropped["cat"] = dropped.get("cat", 0) + (before - len(hit))
                warnings.append("「%s」是品类，已按品类筛选" % kw)
            else:
                warnings.append("「%s」是品类，已有品类条件，忽略" % kw)
            kw = ""
        elif kw.lower().replace(" ", "") in (
                "笔记本", "本子", "笔电", "电脑", "台式机", "台式",
                "主机", "整机", "机型", "机器", "notebook", "laptop"):
            # 这些是泛称，池子里全是笔记本 → 等于不限品类
            warnings.append("关键词「%s」是泛称，已忽略" % kw)
            kw = ""

        # 🔴 2026-12-02：**纯数字关键词也忽略。**
        #
        #    实测「9000」（用户只说了个预算数字）：
        #      模型传 stats(keyword='9000')
        #      → 匹配到名字里含「9000」的机型（R9000P / Y9000P / R9000P 2026）
        #      → 共 11 台，价格 ¥7999~¥29999
        #      → 模型据此答「9000 元预算内，有 11 台，价格从 7999 到 29999」
        #    预算 9000 却说价格到 29999，自相矛盾。
        #
        #    数字不是机型特征，是预算/数量，应该走 budget 参数。
        #
        # ⚠️ 2026-12-02：**warning 的措辞要小心。**
        #    第一版写「预算请用 budget 参数」，模型把这句原样念给用户：
        #      「「9000」是纯数字…要查预算，用 budget 参数。
        #        比如「预算 9000」就传 9000。」
        #    —— 用户不需要知道工具参数怎么传。
        #    改成只陈述"已忽略"这个事实，不教模型怎么做。
        if re.fullmatch(r"[¥￥]?\s*\d+(?:\.\d+)?\s*(?:元|块|rmb|cny)?",
                        kw.lower()):
            warnings.append("「%s」是数字不是机型名，已忽略" % kw)
            kw = ""

    if kw:
        before = len(hit)
        sub = None
        # ① 品牌（含子系列：拯救者/小新/ThinkBook）
        by_brand = AP.brand_models(kw)
        if by_brand:
            ids = {o.get("id") for o in by_brand}
            sub = [o for o in hit if o.get("id") in ids]
        if sub is None:
            # ② 名字智能匹配（「小新16」→「小新 Pro 16」，不误命中内存容量）
            named = AP.lookup_by_name(kw, 40)
            if named:
                ids = {o.get("id") for o in named}
                sub = [o for o in hit if o.get("id") in ids]
        if sub is None:
            # ③ 兜底：去空格子串（型号/显卡类，如 RTX5060）
            kl = re.sub(r"\s+", "", kw.lower())
            sub = [o for o in hit
                   if kl in re.sub(r"\s+", "",
                                   ((o.get("name") or "") + (o.get("spec") or "")
                                    + str(o.get("gpuModel") or "")).lower())]

        if sub:
            hit = sub
            if len(hit) < before:
                dropped["keyword"] = before - len(hit)
        else:
            # 🔴 2026-12-03：**先看这个关键词是不是只命中了「被挡掉的老机型」。**
            #
            #    用户实测：搜「4600H」返回全库 192 台 + warning「匹配不到」。
            #    但那台 R5 4600H 确实在数据里 —— 只是上市 2020 年，
            #    被推荐池挡掉了（见 core.is_stale_offer）。
            #
            #    这时候给「匹配不到」是错的：用户明确指名要这台。
            #    正确做法：从全量（含老机型）里找，找到就返回，并注明「已停产/老款」。
            _stale_hit = []
            try:
                import core as _c
                _kl = re.sub(r"\s+", "", kw.lower())
                for _o in _c._all_offers_with_stale():
                    _blob = re.sub(
                        r"\s+", "",
                        ((_o.get("name") or "") + (_o.get("spec") or "")
                         + str(_o.get("gpuModel") or "")
                         + str(_o.get("chip") or "")).lower())
                    if _kl in _blob:
                        _stale_hit.append(_o)
            except Exception:
                _stale_hit = []

            if _stale_hit:
                hit = _stale_hit
                dropped["keyword"] = before - len(hit)
                warnings.append(
                    "关键词「%s」只匹配到已停产的旧款机型（上市超过 %d 年），"
                    "已单独列出而不是混在在售推荐里"
                    % (kw, getattr(_c, "STALE_YEARS", 3)))
            else:
                # 🔴 关键：匹配不到 → 忽略，不归零，并明确告知
                warnings.append(
                    "关键词「%s」在库里匹配不到任何机型，已忽略它、"
                    "按其他条件检索" % kw)

    # ── 重量上限 ──
    # 🔴 2026-12-02：重量是笔记本选购的核心维度，之前完全没有这个入口。
    #    没有重量数据的机型**排除**（不能因为它没写重量就说它够轻）。
    #
    # ⚠️ 必须走 core.effective_weight()，不能裸读 weightKg ——
    #    库里有「文本里写了重量但结构化字段为空」的机型（实测 6 台），
    #    裸读会把它们当"没重量"排除掉。test_weight 的 W8 专抓这个。
    if max_weight:
        try:
            _mw = float(max_weight)
            before = len(hit)
            _kept = []
            for o in hit:
                _w = core.effective_weight(o)
                if _w and float(_w) <= _mw:
                    _kept.append(o)
            hit = _kept
            if len(hit) < before:
                dropped["max_weight"] = before - len(hit)
            if not hit:
                warnings.append("库里没有重量 ≤%gkg 的机型" % _mw)
        except (TypeError, ValueError):
            warnings.append("max_weight「%s」不是数字，已忽略" % max_weight)

    # ── 排除项 ──
    if exclude:
        if isinstance(exclude, str):
            exclude = [exclude]
        ex = [str(x).strip().lower() for x in exclude if str(x).strip()]

        def _banned(o):
            blob = ((o.get("name") or "") + " " + (o.get("spec") or "") + " "
                    + str(o.get("gpuModel") or "") + " "
                    + str(o.get("chip") or "") + " "
                    + (o.get("brand") or "")).lower()
            for e in ex:
                if e in ("amd", "锐龙", "ryzen") and re.search(
                        r"amd|ryzen|锐龙|radeon", blob):
                    return True
                if e in ("intel", "英特尔", "酷睿") and re.search(
                        r"intel|酷睿|英特尔|core i|ultra\s*\d", blob):
                    return True
                if e in ("nvidia", "英伟达") and re.search(
                        r"nvidia|rtx|gtx|geforce", blob):
                    return True
                if e not in ("amd", "锐龙", "ryzen", "intel", "英特尔",
                             "酷睿", "nvidia", "英伟达") and e in blob:
                    return True
            return False

        before = len(hit)
        hit = [o for o in hit if not _banned(o)]
        if len(hit) < before:
            dropped["exclude"] = before - len(hit)

    # ── 排序 ──
    if budget:
        try:
            b = int(budget)
            hit = sorted(hit, key=lambda o: abs((o.get("price") or 0) - b))
        except (TypeError, ValueError):
            hit = sorted(hit, key=lambda o: o.get("price") or 9e9)
    else:
        hit = sorted(hit, key=lambda o: o.get("price") or 9e9)

    # 🔴🔴 2026-12-03：**价位窗口收窄 —— 推荐结果不许跨度太大。**
    #
    #    用户原话：「每次推荐推荐价位上下就行，每次推荐很多差别很大的
    #              问题很大啊」
    #    追加要求：「1.25 还是太大了，价格越高差别越大」
    #
    #    ⚠️ 为什么不能用百分比：
    #      百分比窗口在低价段和小价段效果完全不同 ——
    #        预营 5000 的 25% = 1250 元（可接受）
    #        预营 15000 的 25% = 3750 元（完全不是一个档次）
    #      用户感知的是**绝对差价**（「差 3000 块」），不是倍数。
    #
    #    修法：**用绝对价差**。
    #      ① 先按预算排序取前 limit 台
    #      ② 找这批里最高价 P_max
    #      ③ 只保留 P_max − max_gap 以上的
    #
    #    max_gap 默认 1500 元（可用 WB_PRICE_GAP 调）。
    #    1500 元的意父：同一价位段（比如都是 8000-9500）才好横向对比，
    #    差 1500 以上已经是不同档次了。
    #
    #    ⚠️ 高价段适当放宽：15000 以上差 1500 占比很小，
    #       用户反而不在意。所以用「固定值 + 极少量弹性」：
    #       gap = max(1500, P_max × 8%)。15000 时上限 1500（8%=1200 更小），
    #       30000 时上限 2400。这样高低价段都合理。
    if budget and hit:
        try:
            # ⚠️ 必须用 _parse_budget 的结果，不能 int(budget) ——
            #    实测 bug：模型传 '9000元' 时 int() 抛异常，
            #    整个价差窗口被静默跳过，于是字符串写法和整数写法
            #    返回不同的台数（90 vs 35），看起来像随机行为。
            _b = _parse_budget(budget)
            if _b is None or _b <= 0:
                raise ValueError("no budget")
            _gap0 = float(os.environ.get("WB_PRICE_GAP", "1500") or 1500)

            # 🔴 锚点用**用户预算**，不用「结果里最贵的」。
            #    实测踩坑：用 _pmax 当锚时，limit 不同 → 头部不同 →
            #    锚点不同 → 同一预算不同写法返回不同台数（35 vs 72），
            #    看起来像随机行为，实际是锚点在漂。
            #
            #    用预算当锚就稳定了：预算 9000 → 窗口固定 [7500, 9000]，
            #    与 limit、与写法都无关。
            #
            #    高价段按 8% 放宽（但不少于 1500），避免 3 万预算被切太碎。
            _gap = max(_gap0, _b * 0.08)
            _lo = _b - _gap
            _kept = [o for o in hit if (o.get("price") or 0) >= _lo]
            if _kept and len(_kept) < len(hit):
                dropped["price_band"] = len(hit) - len(_kept)
                hit = _kept
        except (TypeError, ValueError):
            pass


    # 🔴 2026-12-03：**预算过低导致筛空时，必须给一句能转述的话。**
    #    实测 budget=2000 → total=0、warnings 为空，
    #    模型只能猜「库里没有」，用户不知道真实原因（最低 ¥3699）。
    if not hit and budget:
        try:
            _b2 = int(budget)
            _cheap = min((o.get("price") or 9e9) for o in pool if o.get("price"))
            if _cheap < 9e9:
                warnings.append(
                    "预算 ¥%d 低于库内最低价 ¥%d，没有机型符合"
                    % (_b2, int(_cheap)))
        except (TypeError, ValueError):
            pass


    n = max(1, min(int(limit or 8), 40))
    shown = hit[:n]
    if not shown:
        return json.dumps({
            "total": 0, "items": [],
            "before_filters": n_before,
            "applied": {"keyword": kw or None, "budget": budget,
                        "cat": cat, "exclude": exclude},
            "dropped_by": dropped,
            "warnings": warnings,
            "note": "所有条件叠加后一台都不剩。可以考虑放宽某一条。",
        }, ensure_ascii=False)

    _set_last_items(shown)

    items = []
    for i, o in enumerate(shown, 1):
        # 🔴 2026-12-02：**不给 url。**
        #
        #    实测 15 条的返回是 4541 字符（约 3027 token），
        #    其中 url 占 800 字符（18%，约 533 token）。
        #
        #    而 SYS 明确要求「正文里不写 URL，只写机型名，程序会变成可点链接」，
        #    所以模型**不该**用这个字段。
        #    show_table 渲染表格时从 _last_items() 拿完整对象（含 url），
        #    不依赖这里的 JSON。
        #
        #    省下的 533 token 直接反映在每轮耗时上（第4轮实测 8.2 秒）。
        it = {"n": i, "name": AP.display_name(o),
              "price": o.get("price"),
              "cat": AP.CAT_CN.get(o.get("cat") or "", o.get("cat")),
              "spec": AP._short_spec(o.get("spec"), 60)}
        if with_review:
            # 2026-12-04：补硬参数 —— 91% 机型有电池容量，但模型看不到，
            #    用户问「续航怎么样」时只能答「查不到」。
            _bw = o.get("batteryWh")
            if _bw:
                it["batteryWh"] = _bw
            _w = core.effective_weight(o)
            if _w:
                it.update({"weightKg": _w})
            # 🔴 2026-12-03：实时算，不读旧缓存（见 core._fresh_notes）
            dn = core._fresh_notes(o)
            it["pro"] = [str(x.get("text")) for x in dn
                         if x.get("kind") == "pro" and x.get("text")][:4]
            it["con"] = [str(x.get("text")) for x in dn
                         if x.get("kind") == "con" and x.get("text")][:4]
        items.append(it)

    out = {
        "total": len(hit),          # 过滤后剩多少台
        "shown": len(items),
        "before_filters": n_before,  # 全库多少台（模型能据此知道"库很大"）
        "sorted_by": ("贴近预算" if budget else "价格从低到高"),
        "items": items,
        "hint": "要列给用户看就调 show_table(n=[序号...])",
    }
    if dropped:
        out["dropped_by"] = dropped
    if warnings:
        out["warnings"] = warnings
    return json.dumps(out, ensure_ascii=False)


def t_get_model(name):
    """取某台完整参数。

    🔴 2026-12-01：**查不到时给候选，别只说"没找到"。**
        模型拿到「库里没找到」就只能回用户"没有这台"，
        但它其实可能只是名字差一点（「小新16」→「小新 Pro 16」）。
        给几个相近的，模型能自己纠正或反问用户。
    """
    AP.build_index()
    nm = str(name or "").strip()
    if not nm:
        return "要查哪一台？给我机型名（比如「小新 Pro 16」「拯救者R9000P」）。"

    cands = AP.lookup_by_name(nm, 5)
    if not cands:
        cands = AP.brand_models(nm)
    if not cands:
        # 拿名字里的词再模糊试一次，给模型几个候选
        import re as _re
        parts = [p for p in _re.split(r"[\s/·,，]+", nm) if len(p) >= 2]
        guess = []
        for p in parts:
            guess += AP.lookup_by_name(p, 5)
        seen, uniq = set(), []
        for g in guess:
            if str(g.get("id")) not in seen:
                seen.add(str(g.get("id")))
                uniq.append(g)
        if uniq:
            return ("库里没有叫「%s」的机型。相近的有：%s\n"
                    "（用其中一个准确名字再查一次）"
                    % (nm, "、".join((g.get("name") or "")[:26]
                                    for g in uniq[:5])))
        return ("库里没有叫「%s」的机型，也没找到相近的。"
                "可以问用户确认型号，或用 search_models 按条件搜。" % nm)

    o = cands[0]
    # 🔴 2026-12-03：实时算，不读旧缓存（见 core._fresh_notes）
    dn = core._fresh_notes(o)
    ps = [str(x.get("text")) for x in dn
          if x.get("kind") == "pro" and x.get("text")]
    cs = [str(x.get("text")) for x in dn
          if x.get("kind") == "con" and x.get("text")]
    out = [AP.fmt_offer(o, full=True)]
    if ps:
        out.append("好处：" + "；".join(ps))
    if cs:
        out.append("短板：" + "；".join(cs))
    if len(cands) > 1:
        out.append("（另有相近机型：%s）"
                   % "、".join((c.get("name") or "")[:18] for c in cands[1:4]))
    return "\n".join(out)


def t_stats(field, keyword=None):
    """统计。

    🔴 2026-12-01：**返回里必须带「全库多少台」和「有没有条件被忽略」。**
        否则模型看到「共 1 台」无法分辨是"库里就 1 台"还是
        "我传了个没用的关键词被过滤成 1 台"，就会说"库里没有"。
        这是 docs/工具层隐患审计.md 里那类 bug 的共同结构。
    """
    AP.build_index()
    idx = AP.build_index()
    pool = idx["pool"]
    from collections import Counter
    n_before = len(pool)
    note = ""

    # 🔴 2026-12-02：**field 支持中文和常见别名。**
    #    实测模型传 field='显卡' 会得到「不支持的统计字段：显卡」，
    #    然后它要么重试要么放弃。值传对了、只是语言不同，
    #    不该变成失败。
    _FIELD_ALIAS = {
        "gpu": "gpu", "显卡": "gpu", "显示卡": "gpu", "graphics": "gpu",
        "cpu": "cpu", "处理器": "cpu", "芯片": "cpu", "processor": "cpu",
        "brand": "brand", "品牌": "brand", "厂商": "brand",
        "cat": "cat", "品类": "cat", "类别": "cat", "类型": "cat",
        "category": "cat", "分类": "cat",
        "price": "price", "价格": "price", "价位": "price", "价钱": "price",
        "weight": "weight", "重量": "weight", "轻重": "weight",
    }
    _f = _FIELD_ALIAS.get(str(field or "").strip().lower())
    if _f:
        field = _f

    kw = str(keyword or "").strip()
    if kw:
        # 🔴 2026-12-02：**品类词当 keyword 时，按品类过滤，而不是忽略。**
        #
        #    实测「库里游戏本有多少台」：
        #      模型传 stats(field='cat', keyword='gaming')
        #      —— 它以为 keyword 能筛品类（这个理解是合理的）
        #      → 原来被当成"品类词，已忽略" → 退回全库 227 台
        #      → 用户问游戏本，答案给的是全库，还附一条 warning
        #
        #    正确做法：把品类词当成「只看这个品类」的过滤条件。
        _CAT_WORD = {
            "游戏本": "gaming", "电竞": "gaming", "gaming": "gaming",
            "game": "gaming",
            "轻薄本": "thin", "轻薄": "thin", "办公本": "thin",
            "商务本": "thin", "thin": "thin",
        }
        _cw = _CAT_WORD.get(kw.lower().replace(" ", ""))
        if _cw:
            before = len(pool)
            pool = [o for o in pool if (o.get("cat") or "") == _cw]
            note = "（只看%s）" % AP.CAT_CN.get(_cw, _cw)
            if len(pool) == before:
                note = "（库里没有%s）" % AP.CAT_CN.get(_cw, _cw)
            kw = ""
        elif kw.lower().replace(" ", "") in (
                "笔记本", "本子", "笔电", "电脑", "台式机", "台式",
                "主机", "整机", "机型", "机器"):
            note = "（「%s」是泛称，按全库统计）" % kw
            kw = ""
        # 🔴 2026-12-02：**纯数字也忽略**（见 t_search_models 里的说明）。
        #    实测 stats(keyword='9000') → 只统计名字含「9000」的 11 台，
        #    答「9000 预算内价格到 29999」，自相矛盾。
        #    ⚠️ 措辞只陈述事实，不教模型传参（否则会被念给用户）。
        elif re.fullmatch(r"[¥￥]?\s*\d+(?:\.\d+)?\s*(?:元|块|rmb|cny)?",
                          kw.lower()):
            note = "（「%s」是数字不是机型名，已忽略；下面是全库统计）" % kw
            kw = ""
    if kw:
        # ⚠️ 去空格再比：gpuModel 是「RTX 5060」，传的是「RTX5060」
        kl = re.sub(r"\s+", "", kw.lower())
        sub = [o for o in pool
               if kl in re.sub(r"\s+", "",
                               ((o.get("name") or "") + (o.get("spec") or "")
                                + str(o.get("gpuModel") or "")
                                + str(o.get("chip") or "")
                                + (o.get("brand") or "")).lower())]
        if sub:
            pool = sub
        else:
            note = ("（关键词「%s」在库里匹配不到，已忽略；"
                    "下面是全库统计）" % kw)

    scope = ("全库 %d 台" % n_before) if len(pool) == n_before \
        else ("全库 %d 台里筛出 %d 台" % (n_before, len(pool)))

    def _tail(txt):
        return txt + (" " + note if note else "") + "（%s）" % scope

    if field == "brand":
        c = Counter((o.get("brand") or "未知") for o in pool)
        return _tail("共 %d 台，品牌分布：%s" % (
            len(pool), "、".join("%s %d 台" % (k, v) for k, v in c.most_common(15))))
    if field == "cat":
        c = Counter(AP.CAT_CN.get(o.get("cat") or "", o.get("cat") or "未知")
                    for o in pool)
        return _tail("共 %d 台，品类分布：%s" % (
            len(pool), "、".join("%s %d 台" % (k, v) for k, v in c.most_common())))
    if field == "gpu":
        c = Counter(AP.norm_gpu(o.get("gpuModel")) for o in pool)
        c.pop("", None)
        # 🔴 2026-12-05：**必须先说清独显/核显各多少台。**
        #    原来只写「共 204 台，显卡分布：...」，
        #    用户问「几台独显」时模型会把 204 当成独显数（实际 99 台）。
        _dg = sum(1 for o in pool if o.get("gpuKind") == "discrete")
        _ig = sum(1 for o in pool if o.get("gpuKind") == "integrated")
        _unk = len(pool) - _dg - _ig
        _head = "共 %d 台，其中独显 %d 台、核显 %d 台" % (
            len(pool), _dg, _ig)
        if _unk:
            _head += "、未标注 %d 台" % _unk
        return _tail("%s；显卡型号分布：%s" % (
            _head, "、".join("%s %d 台" % (k, v)
                            for k, v in c.most_common(12))))
    if field == "cpu":
        c = Counter(str(o.get("chip") or "").strip() for o in pool)
        c.pop("", None)
        return _tail("共 %d 台，CPU 分布：%s" % (
            len(pool), "、".join("%s %d 台" % (k, v) for k, v in c.most_common(15))))
    if field == "price":
        ps = sorted(o["price"] for o in pool if o.get("price"))
        if not ps:
            return _tail("没有价格数据。")
        return _tail("共 %d 台，价格 ¥%g ~ ¥%g，中位 ¥%g，平均 ¥%.0f"
                     % (len(ps), ps[0], ps[-1], ps[len(ps) // 2],
                        sum(ps) / len(ps)))
    if field == "weight":
        # 🔴 2026-12-02 新增：用户问「最轻的是哪个」「多重」时需要。
        #    实测「最轻的笔记本是哪个」：模型调 stats(field='weight')
        #    → 得到「不支持的统计字段」→ 它答「库里没有这个说法」。
        #
        # ⚠️ 走 core.effective_weight()，不裸读 weightKg（见 W8）。
        ws = []
        for o in pool:
            _w = core.effective_weight(o)
            if _w:
                ws.append((float(_w), o.get("name") or ""))
        ws.sort()
        if not ws:
            return _tail("没有重量数据。")
        _light = [x for x in ws if x[0] <= 1.5]
        return _tail("共 %d 台有重量数据，%.2fkg ~ %.2fkg，中位 %.2fkg；"
                     "≤1.5kg 有 %d 台。最轻：%s %.2fkg"
                     % (len(ws), ws[0][0], ws[-1][0], ws[len(ws) // 2][0],
                        len(_light), ws[0][1][:24], ws[0][0]))
    return "不支持的统计字段：%s（可用：brand/cat/gpu/cpu/price/weight）" % field


def t_build_pc(picks):
    """把挑好的配件组装成装机单（结构化）。

    🔴 2026-12-03 新增：台式机路径缺"出单"工具。

       原来只有 list_parts（列配件），模型得自己在正文手写一段话，
       前端拿不到结构化数据 → cards=0，界面上就是一大段纯文字，
       没有表格、没有链接、没有总价。实测 3 次里 1 次还完全失败。

       这里对应笔记本的 show_table：模型只输出「哪类选第几个」，
       代码取真实数据、算总价、渲染成结构化清单。

    picks 形如：
      {"gpu": 1, "cpu": 2, "ssd": 3, "ram": 1, "motherboard": 1,
       "psu": 1, "case": 1, "cooler": 1}

      · 键是配件类别（同 list_parts 的 kind）
      · 值是**该类别按价格升序的第几个**（1 起）
      · 没选到的类别可以不传
    """
    if not isinstance(picks, dict) or not picks:
        return json.dumps({
            "ok": False,
            "warnings": ["picks 要是 {类别: 序号} 的对象"],
        }, ensure_ascii=False)

    # 类别 → 中文名
    LABEL = {"cpu": "CPU", "gpu": "显卡", "ram": "内存", "ssd": "固态",
             "storage": "硬盘", "motherboard": "主板", "psu": "电源",
             "case": "机箱", "cooler": "散热"}
    # 装机单展示顺序（主机箱电源散热放最后）
    ORDER = ["cpu", "gpu", "motherboard", "ram", "ssd",
             "cooler", "psu", "case"]

    rows = []
    total = 0
    warnings = []
    for kind in ORDER:
        if kind not in picks:
            continue
        try:
            idx = int(picks[kind])
        except (TypeError, ValueError):
            warnings.append("%s 的序号「%s」不是数字，已跳过"
                            % (LABEL.get(kind, kind), picks[kind]))
            continue
        if idx < 1:
            warnings.append("%s 的序号要从 1 开始" % LABEL.get(kind, kind))
            continue
        items, _lab = AP.lookup_parts(kind, None)
        if not items:
            warnings.append("库里没有「%s」的配件" % LABEL.get(kind, kind))
            continue
        items = sorted(items, key=lambda x: x.get("price") or 9e9)
        if idx > len(items):
            warnings.append("%s 只有 %d 个，第 %d 个不存在"
                            % (LABEL.get(kind, kind), len(items), idx))
            continue
        it = items[idx - 1]
        pr = it.get("price") or 0
        total += pr
        _part = {
            "kind": kind,
            "label": LABEL.get(kind, kind),
            "name": (it.get("name") or "")[:48],
            "price": pr,
            # 🔴 2026-12-04：**优先给购买链接，不是参数页。**
            #    用户点开装机单里的配件，应该能直接买到，
            #    而不是看到一堆参数表。
            "url": it.get("buyUrl") or it.get("url") or "",
            "buyKind": it.get("buyUrlKind") or "zol",
            "urlZol": it.get("url") or "",
        }
        # 🔴 2026-12-03：显卡补显存，装机单上直接能看到是 8G 还是 16G
        if kind == "gpu":
            _v = gpu_vram_of(it.get("name"))
            if _v:
                _part["vramGB"] = _v
        _sp = _part_spec(it, kind)
        if _sp:
            _part["spec"] = _sp
        rows.append(_part)

    if not rows:
        return json.dumps({
            "ok": False, "parts": [], "total": 0,
            "warnings": warnings or ["一个配件都没选到"],
        }, ensure_ascii=False)

    # 提醒该选没选的
    MUST = ["cpu", "gpu", "motherboard", "ram", "ssd", "psu", "case"]
    missing = [LABEL[k] for k in MUST if k not in picks]
    if missing:
        warnings.append("还差这几样没配：" + "、".join(missing))

    out = {
        "ok": True,
        "parts": rows,
        "total": total,
        "count": len(rows),
        "warnings": warnings,
        "hint": ("装机单已生成，用户能看到表格。正文不要再逐条列价格，"
                 "一两句话说清这套适合什么用途即可。"),
    }
    return "$$PCBUILD$$" + json.dumps(out, ensure_ascii=False)


# ══════════════════════════════════════════════════════════════════
# 显卡型号 → 标准显存（GB）
# ──────────────────────────────────────────────────────────────────
# 🔴 2026-12-03：**商品名里 61% 的显卡没写显存，模型分不清档位。**
#
#    用户实测：「要求推荐显卡强一点，推荐的是一样的」——
#    因为它第一次挑的「技嘉 RTX 5060 Ti WINDFORCE MAX」商品名里没写显存，
#    模型只能猜；第二次挑的「WINDFORCE 16G」写明 16G，它才知道是升级。
#
#    这张表按**官方规格**填，型号的显存是固定的，不是店铺差异。
#    用法：商品名里能解析出显存就用商品名（更准），否则查这张表。
#
#    ⚠️ 同一型号有多个显存版本的（5060 Ti 有 8G/16G 两版），
#       表里填**最常见的那版**，并在注释里标出另一版。
_GPU_VRAM = {
    # NVIDIA RTX 50 系
    "5090": 32, "5080": 16, "5070 Ti": 16, "5070": 12,
    "5060 Ti": 8,          # ⚠️ 另有 16G 版（商品名通常写 16G）
    "5060": 8, "5050": 8,
    # NVIDIA RTX 40 系
    "4090": 24, "4080": 16, "4070 Ti": 12, "4070": 12,
    "4060 Ti": 8, "4060": 8,
    # NVIDIA RTX 30 系
    "3090": 24, "3080": 10, "3070": 8, "3060 Ti": 8,
    "3060": 12, "3050": 8,
    # AMD RX 9000 / 7000 系
    "9070 XT": 16, "9070": 12, "9060 XT": 8,
    "7900 XTX": 24, "7900 XT": 20, "7800 XT": 16, "7700 XT": 12,
    "7600": 8,
    # AMD RX 6000 系
    "6900 XT": 16, "6800 XT": 16, "6800": 16, "6700 XT": 12,
    "6600 XT": 8, "6600": 8, "6500 XT": 4,
    # 专业卡
    "6000 Ada": 48,
}


def _part_spec(x, kind):
    """把配件的关键规格压成一句短标签，给模型看。

    🔴🔴 2026-12-03：**字段全部来自 ZOL 参数页抓取，不是猜的。**

       用户质疑过我第一版的做法：「被正则表达式跳过了。
       怎么还有代码限制模型发挥？」

       对 —— 第一版我从商品名用正则猜规格（「海韵SPX750」按末尾数字猜 750W），
       即使猜对也是代码在制造事实，违反「数字必须能追到出处」。

       现在数据来自 ZOL 参数页（页面上写着「显存容量：16GB」「额定功率：750W」
       「核心数量：6个」），抓不到的就留空 —— **空比错好**。
    """
    if not isinstance(x, dict):
        return ""
    k = str(kind or "").lower()
    bits = []

    if k == "gpu":
        v = x.get("vramGB")
        if v:
            bits.append("显存%gG" % v)
        bw = x.get("busWidth")
        if bw:
            bits.append(str(bw))
        vt = x.get("vramType")
        if vt:
            bits.append(str(vt))
        pw = x.get("psuSuggest")
        if pw:
            bits.append("建议电源" + str(pw))

    elif k == "cpu":
        c, t = x.get("cores"), x.get("threads")
        if c and t:
            bits.append("%s核%s线程" % (c, t))
        elif c:
            bits.append("%s核" % c)
        if x.get("baseClock"):
            bits.append(str(x["baseClock"]))
        if x.get("turboClock"):
            bits.append("睿频" + str(x["turboClock"]))
        if x.get("l3Cache"):
            bits.append("L3 " + str(x["l3Cache"]))
        if x.get("socket"):
            bits.append(str(x["socket"]))

    elif k == "ram":
        cap = x.get("capGB")
        if cap:
            sticks = x.get("sticks")
            bits.append("%sG×%s条" % (cap // sticks, sticks)
                        if sticks and sticks > 1 else "%sG" % cap)
        if x.get("gen"):
            bits.append(str(x["gen"]))
        if x.get("mhz"):
            bits.append(str(x["mhz"]))

    elif k in ("ssd", "storage"):
        cap = x.get("capGB")
        if cap:
            bits.append("%gT" % (cap / 1024.0) if cap >= 1024
                        else "%sG" % cap)
        if x.get("form"):
            bits.append(str(x["form"]))
        if x.get("pcie"):
            bits.append("PCIe%s" % x["pcie"])

    elif k == "psu":
        w = x.get("watt")
        if w:
            bits.append("%sW" % w)
        if x.get("cert"):
            bits.append(str(x["cert"]))
        if x.get("modular"):
            bits.append(str(x["modular"]))
        if x.get("efficiency"):
            bits.append(str(x["efficiency"]))
        # 名字和页面矛盾时明确标出来（如「海韵SPX750」页面写 650W）
        if x.get("specConflict"):
            bits.append("⚠页面标%sW与型号名不符" % w)

    elif k == "motherboard":
        if x.get("chipset"):
            bits.append(str(x["chipset"]))
        if x.get("socket"):
            bits.append(str(x["socket"]))
        if x.get("memType"):
            bits.append(str(x["memType"]))

    elif k == "case":
        if x.get("caseType"):
            bits.append(str(x["caseType"]))

    elif k == "cooler":
        if x.get("coolType"):
            bits.append(str(x["coolType"]))

    return " · ".join(str(b) for b in bits if b)



def gpu_vram_of(name):
    """从显卡商品名推断显存（GB），推断不出返回 None。

    优先用商品名里写明的（「...16G」「...O8G」「...8GB」），
    没有就查官方规格表。
    """
    import re as _re
    nm = str(name or "")
    if not nm:
        return None

    # ① 商品名里明确写的（16G / 8GB / O8G / 12G）
    #    注意排除内存/位宽误判：显卡名里出现的 G 基本就是显存
    for pat in (r"(\d{1,2})\s*GB\b", r"O(\d{1,2})G\b", r"(\d{1,2})G\b"):
        m = _re.search(pat, nm, _re.I)
        if m:
            try:
                v = int(m.group(1))
                # 合理范围 2-48G，超出的是型号误匹配（如 5060 里的 60）
                if 2 <= v <= 48:
                    return v
            except (TypeError, ValueError):
                pass

    # ② 查官方规格表（长的先匹配，避免 "5060" 吃掉 "5060 Ti"）
    for key in sorted(_GPU_VRAM, key=len, reverse=True):
        if key in nm:
            return _GPU_VRAM[key]
    return None


def _parts_overview(budget=None, limit=10):
    """一次给出所有配件类别，每类按价格升序取前 limit 个。

    🔴🔴 2026-12-03 第三版（前两版都在犯同一个错：代码替模型筛选项）

       第一版：cap = 预算/4 → 预算 8000 时显卡全被卡在 ¥2000 以下，
               ¥2499 的 RTX 5060 看不到 → 组出来的机器只有 ¥5000。
       第二版：百分位取点 → 还是在决定「给模型看哪几个」。

       **只要代码决定候选范围，就是限制模型。**
       这里只做一件事：每类按价格升序给前 limit 个。
       想看更多就让模型自己传更大的 limit。
    """
    LABEL = [("cpu", "CPU"), ("gpu", "显卡"), ("motherboard", "主板"),
             ("ram", "内存"), ("ssd", "固态"), ("cooler", "散热"),
             ("psu", "电源"), ("case", "机箱")]

    n = max(1, min(int(limit or 10), 40))

    # 预算（用于粗筛，不做分配）
    try:
        b = _parse_budget(budget) if budget else 0
    except (TypeError, ValueError):
        b = 0
    b = b or 0

    groups = []
    for kind, label in LABEL:
        try:
            items, _ = AP.lookup_parts(kind, None)
        except Exception:
            continue
        if not items:
            continue
        items = sorted(items, key=lambda x: x.get("price") or 9e9)

        # 🔴 2026-12-03：**按预算做粗筛（这是执行常识，不是替代选择）。**
        #
        #    实测瓶颈：模型要 4-5 轮才能凑齐配件，每轮 2-4 秒。
        #    因为它第一次只看到一两类，不够做整机决策，只能一类一类补查。
        #
        #    这里按预算排除「明显装不进去」的候选：
        #    单类价格 > 总预算 60% 的不列 —— 一个配件占掉六成预算，
        #    剩下七类没得配，那本来就不是可行配置。
        #
        #    ⚠️ 这不是替模型分配预算（那是之前犯的错），
        #       只是排除物理上组不出来的选项。
        if b > 0:
            _cap = b * 0.6
            items = [x for x in items if (x.get("price") or 0) <= _cap] or items

        # 🔴 2026-12-03：显卡补上显存。商品名里 61% 没写，模型分不清档位，
        #    用户「要求显卡强一点」时就会推荐同规格的。
        _rows = []
        for i, x in enumerate(items[:n]):
            _r = {"n": i + 1, "name": (x.get("name") or "")[:38],
                  "price": x.get("price")}
            if kind == "gpu":
                _v = gpu_vram_of(x.get("name"))
                if _v:
                    _r["vramGB"] = _v
                    _r["name"] = ((x.get("name") or "")[:36]
                                  + "（%dG）" % _v)
            # 🔴 2026-12-03：附上关键规格。
            #    用户说得对：「显存大了确实强」—— 这类硬指标必须让模型看到，
            #    否则「显卡强一点」只能换来同规格的壳。
            _sp = _part_spec(x, kind)
            if _sp:
                _r["spec"] = _sp
            if x.get("buyUrl"):
                _r["buyUrl"] = x["buyUrl"]
                _r["buyKind"] = x.get("buyUrlKind") or "zol"
            _rows.append(_r)
        rows = _rows
        groups.append({
            "kind": kind, "label": label,
            "total": len(items),          # 该品类总数，模型自己判断要不要多要
            "items": rows,
        })

    # 🔴 2026-12-03：**note 措辞会诱导模型补查，必须改。**
    #
    #    原来写「想看更多就再调一次并传更大的 limit」——
    #    实测模型拿到 all 后还是去调 list_parts(kind=psu, limit=15)，
    #    而 all 里明明已经有 psu 的 15 个，内容完全一样，纯属白跑一轮。
    #    每补一轮多 1-2 秒。
    #
    #    改成明确说「已经全给了，别再查」，直接进 build_pc。
    return json.dumps({
        "kind": "all",
        "note": ("这是**全部 8 类配件**，每类按价格升序给前 %d 个。"
                 "已经够组装整套了 —— 不要再单独查任何一个类别，"
                 "直接挑序号调 build_pc。" % n),
        "complete": True,
        "groups": groups,
        "hint": ("8 类都在上面了。挑好型号后立刻调 build_pc，"
                 "把类别映射到 n，如 picks={'gpu':5,'cpu':2,'ssd':3}。"),
    }, ensure_ascii=False)


def t_list_parts(kind, budget=None, limit=8):
    # ⚠️ 默认值必须和函数体里的 limit or 15 一致 —— 之前签名写 6、
    #    函数体写 or 15，结果 6 不是 None 所以 or 不生效，
    #    模型永远只看到 6 个选项，不够它挑。
    """列配件。

    🔴🔴 2026-12-03：**必须精简，否则模型会反复调用直到耗尽轮次。**

       实测日志（用户问「七八千的1T固态的台式机」）：
         轮1 list_parts × 4 → 返回 4 份各 3000 字符
         轮2 list_parts × 5 → 又 5 份
         轮3 空 → 重问 → 吐出 DSML → 再重试 → 还是空
         最终 8.7 秒得到一个空回答

       根因：原来一次返回最多 40 个配件、每条带完整 URL，
       单次 2000-3700 字符。模型面对几十个候选项无法收敛，
       就继续调工具想"再查点"，直到轮数用尽。

       修法：
         · 支持 budget —— 按预算筛，只给买得起的
         · 支持 limit —— 默认只给 6 个（够挑一台），不再是 40
         · 去掉 URL —— 模型不需要看链接（表格由代码渲染）
         · 按价格排序 —— 让模型看到价格梯度，好挑
         · 明确告知总数 —— 模型知道"还有更多"，不用再查
    """
    # 🔴 2026-12-03：kind="all" —— 一次拿全套（避开并行 7 次导致模型卡死）
    if str(kind).lower() in ("all", "*", "全部", "所有"):
        # 🔴 2026-12-03：limit 从 5 提到 20。
        #    诊断发现：模型拿到每类 5 个后嫌不够，会自己再逐个查
        #    gpu limit=40 / ram limit=30 / ssd limit=40 —— 反而更慢更乱。
        #    一次给足，它就不用回头补查了。
        # 明确给 15：all 分支按预算粗筛后总量不大，一次给够
        # 以免模型嫌少再补查（每补一轮多 2-4 秒）
        return _parts_overview(budget=budget, limit=15)

    items, label = AP.lookup_parts(kind, None)
    if not items:
        return json.dumps({
            "kind": kind, "total": 0, "items": [],
            "warnings": ["没有「%s」的配件数据" % kind],
        }, ensure_ascii=False)

    total_all = len(items)

    # 预算筛选
    if budget:
        try:
            b = _parse_budget(budget)
            if b and b > 0:
                items = [x for x in items if (x.get("price") or 0) <= b]
        except (TypeError, ValueError):
            pass

    # 按价格排序（便宜的在前，模型好挑）
    items = sorted(items, key=lambda x: x.get("price") or 9e9)

    # 🔴 2026-12-03：默认从 6 放宽到 15（用户要求给模型完全权限）。
    #    原来默认 6 是为了防模型面对几十个选项收敛不了，但那是 4B 的问题；
    #    deepseek 能自己决定看多少个。上限仍保留 40（防刷屏）。
    n = max(1, min(int(limit or 8), 40))
    shown = items[:n]

    rows = []
    for i, x in enumerate(shown, 1):
        pr = x.get("price")
        _row = {
            "n": i,
            "name": (x.get("name") or "")[:44],
            "price": pr,
        }
        # 🔴 2026-12-03：显卡补显存（商品名 61% 没写，模型分不清 8G/16G 档）
        if str(kind).lower() == "gpu":
            _v = gpu_vram_of(x.get("name"))
            if _v:
                _row["vramGB"] = _v
                _row["name"] = (x.get("name") or "")[:42] + "（%dG）" % _v
        _sp = _part_spec(x, kind)
        if _sp:
            _row["spec"] = _sp
        # 🔴 2026-12-04：带购买链接，模型能判断哪些是"能买到的"
        if x.get("buyUrl"):
            _row["buyUrl"] = x["buyUrl"]
            _row["buyKind"] = x.get("buyUrlKind") or "zol"
        rows.append(_row)

    out = {
        "kind": kind,
        "label": label,
        "total": len(items),          # 筛后数量
        "total_all": total_all,       # 全量数量
        "shown": len(rows),
        "items": rows,
        "hint": ("挑好后**立刻调 build_pc 出单**，不要再查下一类。"
                 "形如 build_pc(picks={'gpu':5})。序号就是上面的 n。"),
    }
    if budget:
        out["budget"] = budget
    if len(items) > n:
        out["note"] = ("还有 %d 个没列出（共 %d 个匹配），"
                       "要更多可以调大 limit" % (len(items) - n, len(items)))
    return json.dumps(out, ensure_ascii=False)


def t_show_table(n=None, ids=None, with_review=False):
    """渲染表格。返回值带特殊标记，answer() 会把它直接展示给用户。

    🔴 用户要求：「代码只干一件事，把模型的回答加工成结构化数据，
                  用哪个代码去结构化输出，模型去挑选」

      · 模型只挑「第几台」或给名字 —— 这是它擅长的判断
      · 表格、链接、价格由代码生成 —— 代码不会抄错

    n 是 search_models 返回的序号（模型只需传 [1,3,5]，几个数字，很省 token）。
    ids 兼容各种写法（id / 名字 / url / url 数字），模型想怎么给都行。
    """
    picked = []

    # ① 优先按序号（最省 token，也最不容易抄错）
    if n:
        # 🔴 2026-12-02：**支持 '1,2' / '[1,2]' 这种字符串写法。**
        #    模型常把数组写成字符串，原来 int('1,2') 失败 →
        #    整个 show_table 返回「没匹配到机型」，用户看到空。
        if isinstance(n, str):
            n = [x for x in re.split(r"[,\s\[\]()、，]+", n) if x.strip()]
        elif isinstance(n, (int, float)):
            n = [n]
        base = _last_items()
        for x in n:
            try:
                i = int(float(str(x).strip()))
            except (TypeError, ValueError):
                continue
            if 1 <= i <= len(base):
                picked.append(base[i - 1])

    # ② 再用 ids 补（模型给了确切名字/ID 时）
    if ids:
        if isinstance(ids, str):
            ids = [v.strip() for v in ids.split(",") if v.strip()]
        for o in _resolve_any(ids):
            if str(o.get("id")) not in {str(p.get("id")) for p in picked}:
                picked.append(o)

    if not picked:
        return ("没匹配到机型。请先调 search_models 拿到候选，"
                "再用 show_table(n=[序号]) 挑。")
    # 🔴 2026-12-01：**把挑中的机型挂出来，给 agent_pure 收集成结构化 cards。**
    #    用户要求「结构化输出交给代码，模型只负责挑选数据」。
    #    模型挑的是"第几台"，代码这边既渲染表格、又产出结构化数据，
    #    前端拿到 cards 就能自己排版（卡片/列表/移动端随便换），
    #    不用去解析 markdown 表格。
    _set_last_picked(picked)
    return "$$TABLE$$" + render_table_by_obj(picked, with_review=with_review)


def _resolve_any(vals):
    """把模型给的任意标识（id / 名字 / url / url 数字）解析成池子里的机型。"""
    AP.build_index()
    pool = AP.build_index()["pool"]
    by_id = {str(o.get("id")): o for o in pool}
    out, seen = [], set()
    for v in vals:
        s = str(v or "").strip()
        if not s:
            continue
        o = by_id.get(s)
        if o is None:
            # URL 里的数字 → 在 url 里找
            m = re.search(r"(\d{6,})", s)
            if m:
                num = m.group(1)
                for x in pool:
                    if num in str(x.get("url") or ""):
                        o = x
                        break
        if o is None:
            # 当名字查
            cands = AP.lookup_by_name(s, 3)
            if cands:
                o = cands[0]
        if o is None:
            # 名字片段兜底
            sl = s.lower()
            for x in pool:
                if sl and sl in (x.get("name") or "").lower():
                    o = x
                    break
        if o is not None and str(o.get("id")) not in seen:
            seen.add(str(o.get("id")))
            out.append(o)
    return out


TOOL_IMPL = {
    "search_models": t_search_models,
    "get_model": t_get_model,
    "stats": t_stats,
    "list_parts": t_list_parts,
    "build_pc": t_build_pc,      # 2026-12-03：台式机出单
    "show_table": t_show_table,
}


# ══════════════════════════════════════════════════════════════════
# 结构化渲染：模型挑完，代码负责排版
# ══════════════════════════════════════════════════════════════════

def render_table(ids, with_review=False):
    """按机型 id 列表渲染成 markdown 表格。"""
    AP.build_index()
    by_id = {str(o.get("id")): o for o in AP.build_index()["pool"]}
    picked = [by_id[str(i)] for i in ids if str(i) in by_id]
    return render_table_by_obj(picked, with_review=with_review)


def render_table_by_obj(picked, with_review=False):
    """按机型对象列表渲染 markdown 表格。

    🔴 这就是用户说的「代码只干一件事：把模型的回答加工成结构化数据」。
      模型说"我要这几台" → 代码查回真实数据 → 渲染表格。
      模型不用背 url，代码不会挑错机型。

    🔴 2026-12-02：**名字统一算一遍，撞名的补价格后缀。**
      库里 5 组机型配置完全相同、名字只差价格尾巴，
      单独调 display_name 会撞名 —— 表格里两行一模一样的名字、
      价格不同，用户不知道该选哪台。
    """
    if not picked:
        return ""
    # 统一算显示名（同批内互不重复）
    try:
        _names = AP._display_names(picked)
    except Exception:
        _names = {}

    def _nm(o):
        return _names.get(id(o))

    if with_review:
        lines = ["| 机型 | 到手价 | 配置 | 好处 | 短板 |",
                 "|---|---|---|---|---|"]
        for o in picked:
            # 🔴 2026-12-03：实时算，不读旧缓存（见 core._fresh_notes）
            dn = core._fresh_notes(o)
            ps = "；".join(str(x.get("text")) for x in dn
                          if x.get("kind") == "pro" and x.get("text"))[:60]
            cs = "；".join(str(x.get("text")) for x in dn
                          if x.get("kind") == "con" and x.get("text"))[:60]
            lines.append(_row(o, ps, cs, name_override=_nm(o)))
        return "\n".join(lines)
    lines = ["| 机型 | 到手价 | 配置 |", "|---|---|---|"]
    for o in picked:
        lines.append(_row(o, name_override=_nm(o)))
    return "\n".join(lines)


def _row(o, pro="", con="", name_override=None):
    # 🔴 2026-12-01：用 display_name，不用原始 name。
    #    原始名字把价格写在括号里（「…/14.6"/¥6299」），
    #    同型号不同版本（触控/非触控）看不出区别 —— 用户实测提出来的。
    #
    # 🔴 2026-12-02：**支持传入预先算好的名字。**
    #    库里 5 组机型配置完全相同、名字只差价格尾巴，
    #    单独调 display_name 会撞名（表格里两行一模一样的名字、价格不同）。
    #    render_table_by_obj 会先用 AP._display_names(picked) 统一算一遍，
    #    撞名的补上价格后缀，再传进来。
    nm = (name_override or AP.display_name(o)).replace("|", "/")
    # 🔴 2026-12-02：价格存疑的机型加标记。
    #    实测 6 台「同型号同CPU，配置更高反而更便宜」——
    #    两条价格来源不同（ZOL 参考价 vs 京东标价），不能直接比。
    #    不改价格（价格是事实），但要让用户知道这个数可能不准。
    if o.get("priceSuspect"):
        nm += " ⚠价格待核"
    u = o.get("url") or ""
    pr = o.get("price")
    # ⚠️ 不要用 [:60] 硬切（会把「100% DCI-P3」切成「100」）
    sp = AP._short_spec(o.get("spec"), 60).replace("|", "/")
    cell = "[%s](%s)" % (nm, u) if u else nm
    prs = ("¥%g" % pr) if pr else "-"
    if pro or con:
        return "| %s | %s | %s | %s | %s |" % (
            cell, prs, sp, (pro or "-").replace("|", "/"),
            (con or "-").replace("|", "/"))
    return "| %s | %s | %s |" % (cell, prs, sp)
