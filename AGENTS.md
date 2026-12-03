# AGENTS.md —— 接手须知

> 写给下一个接手这个项目的 Agent。**先读完这一页再动手。**
> 最后更新：2026-11-11 12:20

> ⚠️ **本文件讲的是「按专业静态匹配」+「数据采集/看板」这条线（243 台、`pick.py`、覆盖率）。**
> 仓库里还有一个**主产品**：`tools\agent\` 的对话式选机助手（97 台，7860 端口）。
> 它的接手文档是 `接手必读-20261116.md`，
> 两者数据口径和代码完全不通用 —— 别把子系统②的做法套到主产品上。
> 三个子系统的关系见 `项目地图.md`（一页看完）。

---

## 1. 这是什么

面向**准大学生按专业选笔记本电脑**的决策工具。核心不是"排行榜"，是一条能核对的推导链：

```
专业 → 高校培养方案里的课程 → 课程对应的软件 → 软件厂商官方系统要求 → 硬件门槛 → 筛机型
```

现在有 243 台机型、311 个专业、一套判定引擎，能跑通「输入专业 + 预算 → 输出该买哪台」。

**项目主目录：`E:\电脑涨价分析\`**
（用户明确要求：项目资料和数据一律放 E 盘，不放 C 盘。这条是硬要求。）

另有一份文档工作区：`C:\Users\23575\WorkBuddy\2026-11-01-17-42-51\`，放着智能体版 PRD 和数据规范，见 §7。

---

## 2. 先跑三条命令，确认环境是好的

```bash
cd /e/电脑涨价分析

python tools/check_majors.py        # 专业表校验，应 7 项全过
python tools/coverage.py            # 覆盖率报告，当前 347/690 = 50.3% 可推荐
python tools/pick.py 建筑学 --budget 8000   # 端到端验证，应给出具体机型
```

**如果 `coverage.py` 的数字和本文档写的差很多，先查数据有没有被动过**，不要直接继续加数据。

---

## 3. 文件地图

### 数据（`data/`）

| 文件 | 是什么 | 能不能改 |
|---|---|---|
| **`majors.json`** | 10 个软件栈组 / 311 专业 / 20 条软件要求 / 17 条来源 | **核心，改前先读 `专业选购模块设计.md`** |
| **`machine_pool.json`** | 243 台机型，规格 + 价格，字段带溯源 | 主要工作面 |
| **`bench.json`** | 24 颗 CPU + 6 张 GPU 跑分，以芯片为主键 | 加芯片在这里加 |
| `field_matrix.json` | 10 组 × 18 字段的 **R / H / - / P 四级矩阵** | 判定规则依据 |
| `specs_verified.json` | 26 台可追溯规格（每字段带 sources） | 高质量子集 |
| `efficiency_ledger.json` | 65 条能效备案（国补要 1 级能效） | |
| `pitfalls.json` / `risks.json` | 踩坑库 / 售后风险库 | |
| `coverage.json` | 覆盖率（脚本生成，别手改） | 生成物 |
| `field_todo.json` | 当前字段缺口（脚本生成） | 生成物 |
| `gaps.json` | 缺口按杠杆率排序（历史版本，口径有误，见 §8） | |

### 工具（`tools/`）

| 文件 | 作用 |
|---|---|
| **`lib_judge.py`** | **判定引擎，唯一实现**。`judge(m, req, r_fields, hard_gates)` → OK / DEGRADED / VIOLATE / UNKNOWN |
| **`price_of()`（在 lib_judge 里）** | **价格读取唯一入口**：到手价 → 三方快照 → 划线价的降级链，并返回口径 |
| `coverage.py` | 跑全量判定，出覆盖率表和卡点 |
| **`pick.py`** | 命令行版「专业 → 推荐」，端到端入口 |
| `check_majors.py` | 专业表 7 项校验 |
| `major_lookup.py` | 专业名解析（支持别名） |
| `build_pool.py` | 三份数据源合并成 machine_pool |
| **`price_multisource.py`** | **多源价格采集**（ZOL detail 页：参考价/平台价/经销商区间） |
| **`apply_prices.py`** | 把采集结果写进 price.list + priceSnapshots（**不碰 net/final**） |
| **`price_report.py`** | 生成价格覆盖率报告（按口径分列） |
| `zol_recrawl.py` / `zol_map_fields.py` | 参数页重爬 / 字段映射 |
| `match_energy_from_params.py` | 能效台账型号精确匹配 |
| `fill_cert_model.py` | 型号码搬进 certModel |
| **`refresh_stats.py`** | **重算 meta.stats**（页面要读，补数据后必跑） |
| **`refresh_all.py`** | **一键刷新全链路**：统计 → 判定 → 报告 → 四张页面 |

### 文档

| 文件 | 内容 |
|---|---|
| **`交付Trae-数据采集任务书.md`** | 外包采集给外部智能体时用的整份提示词。**内部材料，未随仓库发布**（本地在 `_internal/docs/`） |
| `专业选购模块设计.md` | **专业模块的设计依据，改专业表前必读** |
| `国补政策与价格口径.md` | 家电线/数码线两套规则、价格四字段 |
| `电脑风险与售后框架.md` | 设计缺陷与品控 |
| **`人工核对清单.md`** | **当前待人工核的 46 台，见 §6** |
| `README.md` | 早期版本，部分已过时 |

---

## 4. 数据维度（完整）

### 4.1 机型（machine_pool.json 的 machines[]）

```
id / name / brand / cat(th/gaming/desktop)
cpu:   {model, vendor, cores, threads, baseW, maxW, coreSrc}
ram:   {gb, type, config, form, slots, maxGB}        ← form: soldered/sodimm/lpcamm2
storageGB
gpu:   {model, vendor, vramGB, type, tgpBaseW, tgpMaxW, boost}
screen:{sizeInch, widthPx, heightPx, refreshHz, panel, colorGamut{dciP3|srgb|ntsc}, brightnessNit}
batteryWh / weightKg / ports[]
efficiency(1|2|3) / certModel / energyModel / efficiencyStatus
throttle{...}                     ← 持续性能衰减，极少有数据
confidence / dataFrom{}           ← 每个字段来自哪份数据
price: {list, discounts[], net, subsidy, final, basisNote}
priceCapturedAt / shopType / shopName
dataGaps[]                        ← 这台还缺什么，写在这
```

**关键语义（踩过坑，别搞错）**：

- **核显的 `vramGB` 是 `0`，不是 `null`**。核显共享内存、没有独立显存，这是「不适用」不是「缺失」。按 null 算会让 35 台核显机全变成"数据不足"，缺口虚高十几倍。
- **`price` 有四个字段，算涨幅只能用 `net`**。`list` 是划线价、`final` 是到手价、`subsidy` 是补贴。
- **`cat` 只到品类，不分档次**。轻薄/游戏/台式/配件四类。

### 4.2 专业组（majors.json 的 groups[]）

```
id / name / tagline / majors[]（311 个专业名，专科写成 {name, level:"专"}）
software[]                         ← 引用 software 库的 id
stackText                          ← 这组用什么软件，人话
req: {ramMin, ramRec, vramMin, vramRec, gpu, storageMinGB, cpu, basis, rationale}
hardGates[]                        ← 硬门槛，如 [{dim:"ram", min:32}]
mode                               ← 映射到排序侧重
preferCats[]
followups[]                        ← 该追问的问题
```

**门槛只有两种依据，没有第三种**：

- `official`：能追到软件厂商官方 sysreq，必须在 `software[]` 里挂对应软件
- `judgment`：人写判断，`rationale` 必须 ≥40 字，否则校验失败

**未取证的软件不许填数字**。`software` 库 20 条里 10 条有官方来源，10 条是空的——**空的就让它空着**。

### 4.3 字段矩阵（field_matrix.json）

每个字段在每组里有一个级别：

| 级别 | 含义 |
|---|---|
| `R` | 必填，缺了判 UNKNOWN |
| `H` | 硬门槛，不满足判 VIOLATE |
| `-` | 不相关 |
| `P` | 只影响价格/国补，不进判定 |

**`efficiency` 是 P 级**，绝不能当门槛用——否则所有组被能效卡死，得出"0 台可用"。

---

## 5. 判定引擎怎么工作（改之前必须看懂）

`lib_judge.judge()` 的判定顺序：

1. `priceBlockedBy` 存在 → **VIOLATE**（规格和在售 SKU 不是同一台，买不到）
2. 平台不适配（macOS 装不了 Revit / SolidWorks）→ **VIOLATE**（性能差能忍，交不了作业不能忍）
3. 硬门槛：显存、内存、存储、独显 → 任一不够 **VIOLATE**
4. R 级字段缺失 → **UNKNOWN**
5. 降级项（缺 throttle、缺 USB-A、无风扇）→ **DEGRADED**
6. 全过 → **OK**

**两个容易改错的地方**：

- **`ram.gb < req.ramMin` 是硬门槛，不看能不能扩展**。标配 16G 就是 16G，买回来自己加内存要花钱动手，不能算"够用"。所以 `maxGB` 再大也救不了 16G 机型。这是有意设计。
- **`throttle` 绝不能放进 R 级清单**。它缺了应该走降级（"不知道长时间会不会掉速"），而不是"判不了"。曾放进去过，结果视频组 32 台全变 UNKNOWN。

---

## 6. 现在到哪一步了

### 已完成

| 项 | 状态 |
|---|---|
| 机型池 | **71 台** / 15 品牌（2026-11-11 扩池后） |
| CPU 跑分 | 64/71 台可匹配；跑分库 28 颗 CPU + 6 GPU |
| 显卡功耗 tgpW | 全部补齐 |
| **ports 接口** | **70/71 台补齐**（2026-11-11 晚，仅剩星Book Plus 14 因 SKU 存疑未补） |
| 京东实抓价格 | 13 台（2026-11-11，见 §8 第 15 条） |
| 专业覆盖 | 311 个专业 / 10 组 |
| 能出结论 | **705/710 = 99.3%** |
| **能推荐** | **381/710 = 53.7%**（ports 批次 369 → 377 → 屏幕批次 381；音乐音频组 7 个卡点、平面视觉 3 个卡点一次清空） |

### 各组现状（2026-11-11 21:20 coverage 实测，单位=机型×组 判定对）

| 组 | 够用 | 降级 | 不够 | 未知 | 剩余卡点 |
|---|---|---|---|---|---|
| 通识办公 | 70 | 0 | 1 | 0 | — |
| 编程数据 | 41 | 0 | 27 | 3 | ramType×3 |
| 平面视觉 | 15 | 20 | 36 | **0** | ~~colorGamut×3、resolution×1 已清~~ |
| 视频影视 | 5 | 8 | 58 | 0 | —（硬门槛卡住，只能补机型） |
| 三维建筑工业 | 5 | 8 | 58 | 0 | —（同上） |
| 音乐音频 | **46** | 5 | 20 | **0** | ~~ports×7 已清~~ |
| 游戏与数字媒体 | 5 | 8 | 58 | **0** | ~~refreshHz×1 已清~~ |
| 电气与自动化 | 59 | 7 | 4 | 1 | ports×1（星Book Plus 14） |
| 理工实验 | 59 | 7 | 4 | 1 | cores×1 |
| 测绘与空间信息 | 4 | 9 | 58 | 0 | —（同上） |

### 待办（按优先级）

**P0：剩余字段缺口**（2026-11-11 21:40 更新，71 台；第二轮 efficiency/battery 补齐后）

| 字段 | 缺 | 影响 |
|---|---|---|
| `throttle` | 55 台 | 降级项，市面几乎无实测数据，**别当缺口追** |
| `efficiency` 能效 | **3 台** | P 级，只影响国补金额，不进判定。剩：灵越7440（1/2级备案归属）、星Book Plus 14（P1 处置待拍板）、战7000（conflict 待拍板）——**全部等用户拍板，无直读源** |
| `batteryWh` | **2 台** | 蛟龙15K（7640H 版电池未直读，百科 46.74Wh 属 7735H 老系列不可套用）、星Book Plus 14（待拍板） |
| `weightKg` | **1 台** | 星Book Plus 14（待拍板） |
| `cpuId` | 7 台 | 理工实验组判不了 |
| `refreshHz` / `resolution` / `colorGamut` | **0 / 0 / 0** | ✅ 2026-11-11 屏幕批次全部清零 |
| `ports` | **1 台** | 星Book Plus 14（SKU 身份存疑，见下） |

**✅ 第二轮补齐战果（2026-11-11 晚）**：efficiency 34→3 台（31 台写入，含天选6 Pro 苏宁直读 FA608PM 酷睿版 1 级 + 国补资格推断锐龙版）；batteryWh 16→2 台；weightKg 14→1 台。证据全部走 fill_cpuid.py FILLS 留痕，推断级条目均带「⚠️ 未直读」注记。

**✅ 演示前补机（2026-11-11 晚，应用户「继续补充机型+价格搜索快照+不严谨标注」指令）**：`tools/add_demo_machines.py --apply` 共新增 9 台，机型池 71→**80 台**、判定对 710→**800**、可推荐 384→**449（56.1%）**、可出结论 797/800（99.6%，数据不足仅剩 3 对：ramType×1、ports×2）：
- `add-y9000x-2026`（Y9000X 2026：U9-290HX Plus/RTX5060/32G/1T/1.98kg/240Hz OLED，final=15499）
- `add-redmibookpro14-2026`（REDMI Book Pro 14 2026：338H/32G/1T/92Wh/1.48kg，final=7479.15）
- `add-magicbookpro16-2026`（MagicBook Pro 16 2026：338H/32G/1T/92Wh，final=6969.15）
- `add-tianxuan6pro-intel`（天选6 Pro 酷睿版：U9-275HX/RTX5070/16G/2T/90Wh/2.27kg/能效1级，final=15599 第三方店）
- `add-wuwei16pro-2026`（无畏 Pro 16 锐龙版：AI 9 H465/16G/512G/80Wh/1.65kg，final=7999）
- `add-yinxing-p16pro-xingfeng`（隐星 P16 Pro 星风版：U7-251HX/RTX5060/32G/1T/2.5K 300Hz/60Wh/2.05kg，final=11304.15；11304.15÷0.85=13299 整数坐实国补结构，红旗口径①再现）
- `add-r9000p-2026-32g`（R9000P 2026 32G版：R9-8945HX/RTX5060/32G/1T/80Wh/2.55kg，final=16999 第三方店）
- `add-thinkbook16p-2026`（ThinkBook 16p 2026：U7-255HX/RTX5060/32G/1T/2.5K 240Hz/85Wh，final=15999 联想官方参考价）
- `add-jiaolong16pro-5070ti`（蛟龙16 Pro 旗舰版：R9-8945HX/RTX5070Ti 12G 140W/32G/1T/80Wh/2.25kg，页面价 14499→国补 final=12999；⚠️ 5070Ti 版色域 100%sRGB，5070 版才是 DCI-P3，两版屏幕不同易混）

**前 5 台全部 `confidence=low`、`priceSource="2026-11-11 搜索快照 PENDING-VERIFY"`**，后 4 台同模式（含两处口径冲突已写入 basisNote：隐星首发价 11499 vs 常卖 11304.15、蛟龙 dir.jd 14999 vs 健圣 14499）——演示可用，后续统一对齐。

**⚠️ 新发现的三类数据质量问题（2026-11-11 晚，补 ports 时暴露）：**

1. **跨 SKU 混合配置**：`add-thunde-renjian-s`（雷神猎刃S：R7-7745HX+5070+32G 官网无此组合，官网 R7 版原机 16G；京东另有第三方 32G/2T「定制」版）、`add-laikuair16`（来酷Air16：Core5 320 配的却是 Ultra 版的 16G/512G，京东在售是 12G/1T）、`add-laiku-zhan7000`（战7000：记的 R9-8945HX 查无此型号，京东在售锐龙版是 **R9-8940HX**，疑为笔误；另有 Intel i7 版；165Hz/DCI-P3/2.5kg 与京东参数 180Hz/sRGB/2.4kg 三处不符）。三台的 conflict 字段里写了修正方案，**等用户拍板选 A/B/C**，脚本不许自动改。
2. **价格漏记中间券**：宏碁战斧10 Neo S 的 `list` 原记 17999，实际划线价 19999，中间有「满18000减2000」的券没记。**凡是 `list == net` 且 `final = list − subsidy` 的都该怀疑漏了券**——这类错会让降价幅度被低估。
3. **`dataGaps` 数组大面积过时**：字段已经补上但 dataGaps 里还挂着"缺"字样，统计脚本如果信它就会白干。**判断缺不缺只看字段本身是否为空**，dataGaps 只当人读的备注。

**采集分工（用户 2026-11-11 14:47 确认）**：价格由 Agent 用**已登录的 Edge**抓；规格优先走**品牌官网**；抓不到的才人工填。
**最高效的方式**：用户把商品页开好、停在规格参数区，Agent 接管后一张截图就能拿到价格+全套规格。

**P1：价格**（13 台已京东实抓，3 台待核）
已写入：无畏14SE、苍龙18 Pro、暗影精灵 Pro 15、宏碁 战斧9/10、耀世16 Ultra、天选6 Pro、MagicBook Pro 14、荣耀 X14 锐龙版、来酷 Air16、星Book Pro Air 14、来酷 战7000、苍龙16 Pro；另复核天选6（差 0.69，证明历史实采可信）。
**仍待核 3 台**（已标 `pending_jd_verify`）：
- `星Book Plus 14`：搜索返回多个近似名，价格 3993~15094 混杂，无精确 SKU
- `MateBook 14 2026`：京东在售多为鸿蒙版，找不到库里所记 Ultra7 255H SKU
- `a豆 14 Air 2026`：京东在售为锐龙 AI 9 H 465，与库里 R7-8840H 不符，**CPU 型号也要改**
**价格必须来自京东页面，且写明 SKU/店铺/抓取时间。**

**P2：补更多"32G + 8G 显存 + 1T"机型**
视频影视、三维建筑、游戏数媒、测绘四组共 72 个专业，"够用"只有 4~5 台。这是**硬门槛卡住的，补字段救不了，只能补机型**。

**P3：重建 `tools/test.js`**
历史项目有 438 项回归测试，工作区重建时丢了，目前未恢复。改动 `lib_judge.py` 前需要有回归保护。

---

## 7. 另一份资产（C 盘工作区）

`C:\Users\23575\WorkBuddy\2026-11-01-17-42-51\`：

| 文件 | 内容 |
|---|---|
| `PRD-电脑选机智能体.md` | 智能体版产品需求（831 行）：准大学生痛点、必问五问、三把尺子、评测方案 |
| `数据采集规范.md` | 官方数据源清单、33 个字段的采集方法、四条取数规则 |
| `数据溯源清单.md` | 逐颗 CPU 的跑分来源，标了哪些能溯源哪些不能 |
| `专业维度-课程匹配.md` | 3 所学校的真实课程表对比（长沙理工/海南大学/浙工大） |

**注意**：C 盘工作区可能被重建（已经发生过一次，2026-11-11）。**重要的东西都要在 E 盘有一份。**

---

## 8. 踩过的坑（血泪清单，别重犯）

### 数据类

1. **跨来源拼接**：R7 H255 的 R23 曾写成 `2055/15475`——单核取自百度百科的异常值、多核取自 PChome，两个数不属于同一个测试条件。已改为 PChome 同机实测 `1709/15475`。
   → **规则：单核多核必须来自同一次测试。**

2. **同名机型多 SKU**：Redmi Book Pro 14 的 338H 版是 32G+1T 起步；耀世 18 Pro 有三个配置（i7-14650HX / U7-251HX / 270HX+5070）；小新 Air14 有 LCD 和 OLED 两版；MateBook D16 在售是 Linux 版。价差可达 3000。
   → **规则：`spec` 必须写全配置，`priceNote` 注明是哪个 SKU。**

3. **价格不是一个数**：同一个 SKU 能报出四种价（页面标价 / 常规到手 / 国补后 / 叠券极限）。战 66 实测 5799 / 5749 / 4674。
   → **规则：三价并存，`priceBest ≤ price ≤ priceList`。**

4. **核显显存不是缺失**：`vramGB` 应为 0 而非 null。按 null 算，35 台核显全变"数据不足"。

5. **CPU 名称四种写法**：`Ryzen 7 H255` / `R7-H255` / `R7-H260` / `锐龙7 H 260`。不做归一化，判定全部失配（曾只有 5/34 种能匹配）。`machine_pool` 里有 `cpuId` 字段做归一。

### 判定类

6. **同 CPU 配不同显卡是正常的**：天选 7 是 R7 H260 + RTX 5050，天选 6 是 R7 H260 + RTX 5060。校验时如果把 CPU 分和 GPU 分塞进同一个 key 比，会误报冲突。
   → **规则：CPU 校验按 chip 分组只比分，GPU 校验按 gpu 分组比显存/分数。**

7. **`maxGB` 不影响判定**：它不参与 `req` 比较，别把它当杠杆最高的缺口去补（我干过，白补 10 台）。

8. **`efficiency` 是 P 级**：当门槛用会把所有组卡死成"0 台可用"。

### 采集类

9. **内置浏览器直连京东 = 自报家门**：无 cookie、无登录、无历史，京东直接重定向到 `cfe.m.jd.com/privatedomain/risk_handler/`（风控拦截页）。**已发生一次。**
   → **规则：只用用户已登录的 Edge，且窗口必须在前台。内置浏览器不碰电商。**

10. **Edge 扩展在窗口后台时会超时**：截图、滚动、`tabs_claim` 都会 timeout。DOM 快照也只返回导航元素，抓不到商品主体。
    → **正确做法：用户手动打开页面并等加载完，用 `tabs_claim` 接管已渲染的页面。**

11. **京东页面主体抓不到 DOM，但截图能拍到**：`dom_cua_get_visible_dom` 只返回导航/按钮，价格和规格都在异步渲染层。
    → **正确做法：滚到「规格参数」区再截图**，一屏能同时拿到价格、CPU、显卡、分辨率、刷新率、插槽数、净重、能效网规格型号（2026-11-11 耀世16 Ultra 实测成功）。
    → **「规格抓不到」是错的结论，实际只是没滚到位置。**
    → **先 `tab_focus` 把标签切到前台**：后台标签（`selected: false`）截图必超时，这是最常见的失败原因。2026-11-11 实测：claim 后 selected:false 连超时 3 次，focus 后立刻成功。
    → 截图两个通道都要试：`tab_screenshot` 与 `cua_execute{screenshot}`，常有一个成功、另一个超时；都超时就稍等再试。页面标题正常即说明没触发风控。
    → 搜索页截图能直接读到多个 SKU 的补贴后价，比逐个进商品页快三倍。
    → **滚动要按元素定位，不要盲滚像素**（2026-11-11 用户原话「你再下滑不就是了，我已经翻到了」）：
      用 `page.locator("text=规格参数").first.scroll_into_view_if_needed()` 直接定位，
      比"滚 3 屏"准得多，也少一轮无谓的等待。盲滚固定像素经常滚过头或不到，白等好几轮。
    → 用户在前台手动翻到规格区、我直接读——这个协作模式比我自己滚更快，可继续用。

12. **能效要用「能效网规格型号」查**：搜"天选"查不到，得搜"FA608"这种字母码。营销名在能效网一条都没有。

### 工程类

13. **C 盘工作区会被重建**：2026-11-11 发生过一次，`prices.json`（83KB）、`tools/`（438 项测试）、`电脑涨价趋势.html`（139KB）全丢，回收站里也没有。
    → **规则：数据落盘第一件事就是复制到 E 盘。**

14. **别猜 id**：按命名规律猜机型 id 会全错。先 `python -c "import json;..."` 导出真实 id 再用。

15. **三方价格偏差方向相反，且偏差很大**（2026-11-11 用京东页面逐台核对 9 台后确认）：
    - **学生机清单 / 微信文章的「国补后参考价」严重偏低**：天选6 Pro 记 6933，京东实际 10299（**差 3366**）；荣耀 MagicBook Pro 14 记 7000，实际 7904；暗影精灵 Pro 15 记 9498，实际 9999
    - **ZOL 偏高**：宏碁 战斧10 记 18149，京东自营 16499（高 1650）；战斧9 记 15199，实际 14449
    - **IT之家偏低**：苍龙18 Pro 记 10499，实际 10899
    - → **只用京东页面价，且必须在 `basisNote` 写明是哪个 SKU、哪家店、何时抓的**
    - → 同一机型在京东常有 5~7 个报价（不同内存/显卡/店铺），别只存一个数就当唯一答案

16. **SKU 混淆是最常见的错价来源**：无畏14SE 的 1080p 版 ¥3654 与 2.5K 144Hz 版 ¥4844 是两个 SKU；苍龙18 Pro 的 5060 版 ¥10899、5070 版 ¥11099 起、顶配 ¥14099。价格必须对上 `spec` 的配置。

17. **`cpuId` 归一化要批量做**：同一个 CPU 有 `Ryzen 7 H255` / `R7-H255` / `锐龙7 H 260` 等四种写法。新增机型后要重跑归一化，否则判定失配（曾只有 5/34 种能匹配）。规则写在 `tools/` 的归一化脚本里，`bench.json` 以芯片 id 为主键。

18. **历史 `crawl/` 实采数据是可信的**：天选6 复核实付 ¥12898.69，库中 ¥12898，差 0.69。**不要重抓那 60 多台**，只需核自己新加、价格来自清单的机型。

19. **沙箱可能整体不可用**：2026-11-11 出现过 `SandboxError(0xFFFFF826): center 规则快照不可用`，`Bash`/`PowerShell`/非沙箱模式全挂，但 `Read`/`Edit` 与浏览器工具仍可用。重启 WorkBuddy 后恢复。此时不要硬写文件，先攒数据。

20. **ZOL 参数表其实有 CPU型号 / 内存容量 / 硬盘容量 / 分辨率**（2026-11-16 实测推翻旧注释）。
    `zol_fetch.py` 里那句「参数表没有这四项，只能从标题抠」是**错的**，按它做导致
    cores 缺 163 台、vramGB 缺 167 台、tgpMaxW 全空。参数页 56 个字段里应有尽有，
    而且 `CPU型号` / `显卡芯片` 比标题串准得多。
    → **规则：先抓参数页并按 `newPmName_N / newPmVal_N` 解析，标题串只做兜底。**
    → 表头有两种写法（`<th><span id>` 与 `<a id>`），只匹配一种会漏一半字段；
      值里嵌营销尾巴（`16GB 极速运行`、`1TB>`），必须剥。

21. **键名必须与 `lib_judge.field_value` 对齐**：它读 `screen.colorGamut` / `screen.brightnessNit`。
    `zol_to_pool.py` 曾写成 `screen.gamut` / `screen.brightness`，导致 86 台色域、
    96 台亮度**在库里但判定引擎看不见**，平面视觉组一直误报「缺 colorGamut」。
    → **规则：新增字段前先 grep `lib_judge.py` 确认它读的键名；两套键名并存等于没数据。**

22. **`skuLabel` 不是 CPU 型号**：ZOL 的 skuLabel 常是机型后缀（`M4/8G`、`M7`、`M5`），
    按「M数字 = 苹果芯片」解析会把 5 台 Intel 机器标成 Apple M4/M5
    （`zol-392779` 华硕 2014 款 i7-4710HQ 被标成 Apple M4）。
    → **规则：CPU 只认参数页 `CPU型号`；`M4`/`M5` 这种 2-3 字符值一律视为可疑。**

23. **CPU 厂商不许有 else 兜底**：旧代码 `"AMD" if ... else "Apple" if ... else "Intel"`，
    把华为麒麟 XE90 / X90 Plus 判成 Intel。这类错不报错、不告警，只有拿 CPU 去
    bench.json 匹配时才失配，看数据完全看不出来。
    → **规则：`vendor_of()` 认不出返回 None，绝不默认 Intel。**

24. **ZOL 参数页 ≠ 全字段齐全**：约 109 台的页面**根本没有**电商报价，
    17 台拯救者只有「无线网卡/有线网卡」没有任何接口键，44 台没有「插槽数量」也没有
    「N GB × M 条」配置。
    → **规则：这些是数据源边界，不是解析 bug。填不出来就留空**，不许拿
    「千兆以太网」推 ports（会让 `port_has(m,'usb-a')` 判 False，把不知道说成缺）。

25. **价格三字段（net / final / subsidy）只能来自京东商品页直读**，且**必须登录**。
    2026-11-16 实测：`p.3.cn` 超时、`item-soa` 返回风控页、PC 页 35KB 空壳、
    搜索页重定向 `risk_handler`、移动页能开但价格下发占位 `"price":"1"`。
    ZOL 的「电商报价」是**平台标价快照**，写进 `net`/`final` 会直接污染涨价分析。
    → **规则：ZOL 快照只进 `priceSnapshots` 或 `price.list`，永不进 net/final。**

26. **别用 PowerShell 改这份文件**：`Get-Content -Raw` 按 GBK 读 UTF-8，再
    `Set-Content -Encoding UTF8` 写回会变双重编码（mojibake），整个文件报废。
    改 `.md`/`.json` 一律用编辑工具的字符串替换，或 Python 显式 `encoding="utf-8"`。
    （2026-11-16 踩过，靠 `git checkout -- AGENTS.md` 救回。）

27. **能效网 API 需登录**（2026-11-16 实测）：它是 Vue SPA，后端在 `/admin-api/`，
    连公开的 `system/dict-data/list-all-simple` 都返回 `{"code":401,"msg":"账号未登录"}`。
    这就是为什么 `energy_query.py` 走「Edge 无障碍树」而不是 HTTP。
    → **规则：能效等级优先用 `产品型号` 去 `efficiency_ledger.json` 本地精确匹配**
      （`tools/match_energy_from_params.py`，已补 11 台）；在线查询必须先有登录态。
    → 匹配用 `产品型号` / `certModel`，**不用营销名** —— 中文名在能效网一条都搜不到。
    → 备案是**按型号码**登记的，同型号码下不同 GPU 配置共用一条备案，写入时要留
      `efficiencyBasis` 说明这是型号级匹配。

28. **ZOL detail 页的天猫价不可信，会污染 price.list**（2026-11-16 实测）。
    ZOL 详情页有三个价格容器：`price__reference`（参考报价）、`_j_local_price`（经销商区间）、
    `FreeVer2_{jd,tmall,suning}`（平台价）。前两个准，**`tmall` 那个落在推荐位里**。
    硬证据：3 台配置完全不同的「机械革命极光X」（RTX4060/4060/4070）拿到**同一个**天猫价 5788；
    全量统计 `tmall` 里 6500 出现 9 次、8698/5788/18799 各 5 次，而 `zolRef`/`jd` 重复度正常。
    污染后果：`price.list` 被写成天猫价，偏差最大 ±14500（`zol-2125908` 15499→29999）。
    → **规则：`tmall` 只保留「全库唯一」的取值，重复≥2 一律丢弃**（`price_multisource.drop_unreliable`）。
    → **规则：`price.list` 只能用 `zolRef`，不能用天猫价**（`fix_list_from_zolref.py` 已修 51 台）。
    → 详情页上还有大量 `interest-compare` 区块是**「相关产品」其他机型**的价格，
      绝不做全页「￥数字」搜索。

29. **三方快照价不许写进 `net`/`final`**。这两个是「到手价」语义，是算涨幅的唯一依据。
    用户 2026-11-16 放宽了数据源（「三方也可以，不用京东」），但**没有**放宽口径。
    把 ZOL 参考价塞进 `final` 能凑出 100% 覆盖率，代价是涨价分析全错。
    → **规则：价格读取一律走 `lib_judge.price_of()`**，它返回 `(价格, 口径, 来源)`，
      口径分 `到手价` / `参考价` / `无价` 三档，展示时必须带上口径标注。

30. **四张 HTML 不会自己跟着数据更新**（2026-11-16 出过事故）。
    数据补到 11-16，页面还停在 11-08~11-10，用户打开看到的是两周前的机型数与价格。
    而且顺序有依赖：`coverage.py` 必须早于 `make_pick_page.py`，
    否则页面嵌的是**旧判定**；`refresh_stats.py` 必须早于建页，否则统计是旧数字。
    → **规则：改完数据一律跑 `python tools/refresh_all.py`**（7 步，失败即停）。
    → 注意 `refresh_stats.py` 默认演练模式，`refresh_all.py` 已替你加 `--apply`；
      手工单跑时**必须自己加**，否则「✓ 成功」但一个字节都没写（踩过）。

31. **`meta.stats` 是手写快照，会漂移**。2026-11-16 实测：
    `withPrice` 记 62 / 实际 236，`withEfficiency` 记 36 / 实际 81。
    `make_pick_page.py` 把这个 stats 直接嵌进页面，用户在「按专业选电脑.html」
    上看到的就是两周前的数字 —— 看着像真的，其实早错了。
    → **规则：stats 只由 `refresh_stats.py` 从 machines 数组实算，不许手改。**
    → `dataFrom.spec` 的值是**来源名**（`zol` / `specs_verified.json` / 各快照描述），
      不是布尔。直接 `if ...get("spec")` 会把 zol 来源也算成「来自 specs」
      （首版就把 fromSpecs 算成 243）。

32. **`efficiencyEvidence` 字段已不存在**。`make_energy_report.py` 旧代码读
    `m["efficiencyEvidence"]["filings"]`，而全 243 台该字段都是 None，
    直接 `AttributeError: 'str' object has no attribute 'get'`（页面生成崩）。
    能效证据现在分散在 `dataFrom.efficiency`（台账匹配写的「型号/备案号」）、
    `efficiencyBasis`、`certModel` 三处。
    → **规则：读这类「历史字段」前先 `python -c` 扫一遍全库类型分布，别假设结构还在。**

---

## 9. 项目纪律（红线）

1. **每个数字都要能追到底，追不到就说追不到。** 没有第三种状态——要么 `official` 有来源，要么 `judgment` 写明理由。
2. **未取证不许填数字。** 10 条软件要求空着就空着，不要"估一个合理值"。
3. **不适用 ≠ 缺失。** 核显没显存是 0 不是 null；内存条没 CPU 是 null 不判 0 分。
4. **价格只认京东商品页。** ZOL、什么值得买、IT之家的报道价一律不用（用户 2026-11-11 明确要求）。
5. **数据放 E 盘。** C 盘工作区随时可能没。
6. **改 `lib_judge.py` 前先跑 `coverage.py` 记下基线**，改完对比，数字异常就先查别的地方。
7. **不要为了数字好看放宽门槛。** "能推荐 53.7%" 低就是低，那是市场现实（32G+独显的机型本来就少），不是脚本不行。
8. **合并外部补丁只走 `tools/merge_patch.py`。** 它有字段白名单，`cpu/gpu型号/ram.gb/storageGB` 被硬编码拒绝——改这些会直接翻转判定结论，必须人来决定。演练（不带 `--apply`）先看 diff，再真写。
9. **来源分级（用户 2026-11-11 明确）**：规格类主来源必须是**京东商品页或品牌官网**；第三方报道（IT之家、什么值得买、百科、闽南网等）**只做交叉验证**，不能当主来源。没有主来源的数字不填。evidence 里要写明谁是主来源、谁是交叉。已按此修订：猎刃S（官网+官方渲染图为主）、战7000（京东参数页为主）、无界15X Pro（官网+京东自营为主）。

10. **🔴 每次改完 bug，服务端必须推送。**（用户 2026-12-03 明确要求）

    **改完代码只做一半等于没做。** 必须走完这四步，缺一步都算没完成：

    ```powershell
    # ① 清字节码 + 杀旧进程 + 重启
    cd E:\电脑涨价分析\tools\agent
    Remove-Item __pycache__\*.pyc -Force
    Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
      Where-Object { $_.CommandLine -match 'server\.py' } |
      ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
    Start-Sleep -Seconds 4
    # 然后按标准参数重新 Start-Process

    # ② 确认服务跑的是新代码
    #    /api/health 的 code_newer_than_proc 必须是 False

    # ③ 提交
    git add -A && git commit -m "..."

    # ④ 推送
    git push origin main
    ```

    **为什么这条要写进红线**：
    - 踩过不止一次——改了代码没重启，测了一下午发现跑的是旧字节码
      （`/api/health` 的 `code_newer_than_proc` 字段就是为此加的）
    - 只提交不推送，别人（含用户从别的机器）拉不到，等于没改
    - 只推送不重启，用户当场测的还是旧行为

    **验证口诀**：`代码最新=True` + `git 本地=远端` + 用户能测到新行为。

---

## 10. 一句话交接

> 数据在 `E:\电脑涨价分析\data\`，判定引擎是 `tools/lib_judge.py`，端到端入口是 `tools/pick.py`。
> 现在能做「输入专业+预算 → 输出机型」，覆盖 **243 台机、311 个专业**，可推荐率 **45.4%**（2283/2430 可出结论）。
> **2026-11-16 大补两轮**（详见 `docs/归档-20261116/数据补齐报告-20261116.md`、`docs/归档-20261116/价格覆盖率报告-20261116.md`）：
> ① 字段：R 级缺口 1001 对 → **147 对**，能出结论 58.8% → **94.0%**；
> ② 价格：接了 ZOL 三方源，`price.list` 34 台缺 → **6 台缺（97.5%）**，
>    `priceSnapshots` 覆盖 158 台，至少有一个价格来源 **235/236 = 99.6%**。
> **`price.net`/`final` 仍是 80/236 = 33.9%** —— 那是京东直读的到手价，需登录才能补，本轮没动。
> 价格读取一律走 `lib_judge.price_of()`（到手价 → 三方快照 → 划线价降级链 + 口径标注），
> **不许把快照价写进 net/final**（会让涨价分析全错）。
> 剩余 147 对的卡点已逐项查清，全部是**数据源边界**（页面确实没有该字段）或**7 台手机**造成的虚高。
> **7 台手机待用户拍板是否删除**（iPhone / vivo / 华为nova / Redmi Note / Pura X，从 ZOL 列表页误采）——
> 已在**字段映射与价格写入两处**跳过，不影响统计。
> **四台机型等用户拍板**（猎刃S / 来酷Air16 / 战7000 / a豆14 Air CPU 型号，conflict 字段里写了 A/B/C 方案），不许自动改。
> **任何数字都要能指回原文，指不回去的宁可空着。**
> **价格红旗两条：① list 带 `.15` 结尾 = 国补后价被误记为划线价；② final≠list 且 discounts 空+sub=0 = 数学链断裂。**
> **补数据前先跑 `coverage.py` 记基线**，补完对比；数字异常先查键名错位 / 天猫价污染（见 §8.21、§8.28）。
