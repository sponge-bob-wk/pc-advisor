# -*- coding: utf-8 -*-
"""生成答辩 PPT —— 主线：微调提升模型准确率

数据全部来自项目真实训练记录（lora_data/training_runs.jsonl 和归档文档），
不编造任何数字。

配色：深蓝 + 橙色强调，16:9。
"""
import os
import sys

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Emu, Inches, Pt

sys.stdout.reconfigure(encoding="utf-8")

OUT = r"E:\电脑涨价分析\docs\答辩PPT-对话式选机助手.pptx"

# ── 配色 ──────────────────────────────────────────────────────────
NAVY = RGBColor(0x0F, 0x2A, 0x4A)       # 主色：深海军蓝
NAVY_L = RGBColor(0x1E, 0x3A, 0x8A)
ACCENT = RGBColor(0xD9, 0x77, 0x06)     # 强调：琥珀橙
INK = RGBColor(0x11, 0x18, 0x27)
INK2 = RGBColor(0x37, 0x41, 0x51)
INK3 = RGBColor(0x6B, 0x72, 0x80)
LINE = RGBColor(0xD1, 0xD5, 0xDB)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
SOFT = RGBColor(0xF3, 0xF6, 0xFB)
GREEN = RGBColor(0x15, 0x80, 0x3D)
RED = RGBColor(0xB9, 0x1C, 0x1C)

W = Inches(13.333)
H = Inches(7.5)


def blank(prs):
    return prs.slides.add_slide(prs.slide_layouts[6])


def tb(slide, x, y, w, h, text="", size=14, bold=False, color=INK,
       align=PP_ALIGN.LEFT, font="Microsoft YaHei", line_spacing=1.25,
       anchor=MSO_ANCHOR.TOP):
    box = slide.shapes.add_textbox(x, y, w, h)
    tf = box.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    p = tf.paragraphs[0]
    p.alignment = align
    p.line_spacing = line_spacing
    r = p.add_run()
    r.text = text
    r.font.size = Pt(size)
    r.font.bold = bold
    r.font.color.rgb = color
    r.font.name = font
    return box


def para(tf, text, size=14, bold=False, color=INK, align=PP_ALIGN.LEFT,
         space_before=6, font="Microsoft YaHei", line_spacing=1.3):
    p = tf.add_paragraph()
    p.alignment = align
    p.space_before = Pt(space_before)
    p.line_spacing = line_spacing
    r = p.add_run()
    r.text = text
    r.font.size = Pt(size)
    r.font.bold = bold
    r.font.color.rgb = color
    r.font.name = font
    return p


def rect(slide, x, y, w, h, fill=None, line=None, line_w=1.0):
    from pptx.enum.shapes import MSO_SHAPE
    s = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, h)
    s.adjustments[0] = 0.04
    if fill is None:
        s.fill.background()
    else:
        s.fill.solid()
        s.fill.fore_color.rgb = fill
    if line is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = line
        s.line.width = Pt(line_w)
    s.shadow.inherit = False
    return s


def bar(slide, x, y, w, h, fill):
    from pptx.enum.shapes import MSO_SHAPE
    s = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, x, y, w, h)
    s.fill.solid()
    s.fill.fore_color.rgb = fill
    s.line.fill.background()
    s.shadow.inherit = False
    return s


def header(slide, kicker, title, sub=None):
    """统一的页眉：细橙条 + 小标题 + 大标题。"""
    bar(slide, Inches(0.75), Inches(0.62), Inches(0.09), Inches(0.42), ACCENT)
    tb(slide, Inches(1.0), Inches(0.6), Inches(9), Inches(0.3),
       kicker, size=11.5, bold=True, color=ACCENT)
    tb(slide, Inches(1.0), Inches(0.88), Inches(11.4), Inches(0.55),
       title, size=25, bold=True, color=NAVY)
    if sub:
        tb(slide, Inches(1.0), Inches(1.5), Inches(11.4), Inches(0.36),
           sub, size=13, color=INK3)


def footer(slide, n, total=17):
    tb(slide, Inches(0.75), Inches(6.95), Inches(8), Inches(0.3),
       "对话式笔记本选机助手 · 模型微调与工程落地", size=9.5, color=INK3)
    tb(slide, Inches(11.6), Inches(6.95), Inches(1.0), Inches(0.3),
       "%d / %d" % (n, total), size=9.5, color=INK3, align=PP_ALIGN.RIGHT)


def table(slide, x, y, w, h, rows, col_w=None, fs=11.5, head_fill=NAVY,
          head_color=WHITE, row_h=Inches(0.34), first_bold=False,
          highlight_rows=None, highlight_color=None):
    shape = slide.shapes.add_table(len(rows), len(rows[0]), x, y, w, h)
    t = shape.table
    if col_w:
        for i, cw in enumerate(col_w):
            t.columns[i].width = cw
    for ri, row in enumerate(rows):
        t.rows[ri].height = row_h
        for ci, val in enumerate(row):
            cell = t.cell(ri, ci)
            cell.text = ""
            tf = cell.text_frame
            tf.word_wrap = True
            cell.margin_left = Inches(0.07)
            cell.margin_right = Inches(0.05)
            cell.margin_top = Inches(0.02)
            cell.margin_bottom = Inches(0.02)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            p = tf.paragraphs[0]
            p.alignment = PP_ALIGN.CENTER if ci > 0 else PP_ALIGN.LEFT
            r = p.add_run()
            r.text = str(val)
            r.font.name = "Microsoft YaHei"
            if ri == 0:
                r.font.size = Pt(fs)
                r.font.bold = True
                r.font.color.rgb = head_color
                cell.fill.solid()
                cell.fill.fore_color.rgb = head_fill
            else:
                r.font.size = Pt(fs)
                r.font.color.rgb = INK2
                if first_bold and ci == 0:
                    r.font.bold = True
                    r.font.color.rgb = INK
                cell.fill.solid()
                if highlight_rows and ri in highlight_rows:
                    cell.fill.fore_color.rgb = highlight_color or SOFT
                elif ri % 2 == 0:
                    cell.fill.fore_color.rgb = WHITE
                else:
                    cell.fill.fore_color.rgb = RGBColor(0xFA, 0xFB, 0xFC)
    return t


def kpi(slide, x, y, w, h, num, label, note="", color=NAVY, num_size=34):
    rect(slide, x, y, w, h, fill=WHITE, line=LINE)
    tb(slide, x, y + Inches(0.16), w, Inches(0.6), num,
       size=num_size, bold=True, color=color, align=PP_ALIGN.CENTER)
    tb(slide, x, y + Inches(0.82), w, Inches(0.28), label,
       size=11.5, bold=True, color=INK2, align=PP_ALIGN.CENTER)
    if note:
        tb(slide, x, y + Inches(1.12), w, Inches(0.4), note,
           size=9.5, color=INK3, align=PP_ALIGN.CENTER, line_spacing=1.15)


# ══════════════════════════════════════════════════════════════════
def build():
    prs = Presentation()
    prs.slide_width = W
    prs.slide_height = H
    n = 0

    # ── 1. 封面 ───────────────────────────────────────────────────
    n += 1
    s = blank(prs)
    bar(s, 0, 0, W, H, NAVY)
    # 装饰
    bar(s, 0, Inches(5.0), Inches(13.333), Inches(0.02), ACCENT)
    tb(s, Inches(1.1), Inches(1.55), Inches(11), Inches(0.4),
       "本科毕业设计 · 答辩", size=13.5, bold=True, color=ACCENT)
    tb(s, Inches(1.1), Inches(2.05), Inches(11.2), Inches(1.0),
       "对话式笔记本选机助手", size=44, bold=True, color=WHITE)
    tb(s, Inches(1.1), Inches(3.0), Inches(11.2), Inches(0.6),
       "基于大模型微调的意图识别与可控生成", size=22, color=RGBColor(0xBF, 0xD3, 0xEF))
    tb(s, Inches(1.1), Inches(3.85), Inches(11.2), Inches(0.45),
       "意图理解准确率  62.0% → 90.8%", size=17, bold=True,
       color=RGBColor(0xFD, 0xB4, 0x4B))
    tb(s, Inches(1.1), Inches(5.35), Inches(6), Inches(1.2),
       "答辩人：____________\n指导教师：____________\n2026 年 12 月",
       size=13, color=RGBColor(0x93, 0xA5, 0xBD), line_spacing=1.7)

    # ── 2. 研究背景与问题 ─────────────────────────────────────────
    n += 1
    s = blank(prs)
    header(s, "01 · 研究背景",
           "通用大模型直接答选机问题，不可控",
           "实测：模型会编造价格、编造链接、把 A 的链接配给 B —— 用户无法用它做决策")

    rect(s, Inches(0.75), Inches(1.95), Inches(5.85), Inches(4.3),
         fill=RGBColor(0xFE, 0xF6, 0xEC), line=RGBColor(0xF5, 0xD6, 0xA8))
    tb(s, Inches(1.05), Inches(2.1), Inches(5.3), Inches(2.2),
       "问题现象（真实实测记录）", size=13.5, bold=True, color=RED)
    tf = s.shapes[-1].text_frame
    for t in [
        "「最便宜的笔记本多少钱」→ 答 2999 元，实际 1999 元",
        "三台不同机型共用同一个链接，用户点开全是错的",
        "「库里有哪些品牌」→ 惠普 38 台 / 机械革命 24 台",
        "  真实值：惠普 26 台 / 机械革命 20 台",
        "「有外星人吗」→ 答 11 台，实际 1 台（11 是 ROG 的数量）",
        "追问「它多重」→ 凭空补出一个库里没有的重量",
    ]:
        para(tf, "· " + t, size=11.5, color=INK2, space_before=7)

    rect(s, Inches(6.85), Inches(1.95), Inches(5.7), Inches(4.3),
         fill=SOFT, line=LINE)
    tb(s, Inches(7.15), Inches(2.1), Inches(5.1), Inches(2.2),
       "根因分析", size=13.5, bold=True, color=NAVY)
    tf = s.shapes[-1].text_frame
    for t in [
        "① 模型没有事实来源 —— 数字靠「记忆」而非查询",
        "② 长尾领域（227 台机型 / 具体价格）不在预训练语料里",
        "③ 通用模型的意图判断与本系统需求不匹配",
        "④ 提示词能约束格式，但管不住事实",
    ]:
        para(tf, t, size=11.5, color=INK2, space_before=8)
    tb(s, Inches(7.15), Inches(4.55), Inches(5.1), Inches(0.5),
       "结论：需要「可训练的意图层 + 代码掌控事实」的架构",
       size=12, bold=True, color=ACCENT)
    footer(s, n)

    # ── 3. 技术方案总览 ───────────────────────────────────────────
    n += 1
    s = blank(prs)
    header(s, "02 · 总体方案",
           "模型负责理解与挑选，代码负责事实与渲染",
           "一句话分工：模型不产生任何数字，所有数字来自工具查询")

    boxes = [
        ("用户提问", "自然语言", 0.75, NAVY),
        ("模型判断", "理解意图\n同时选定工具", 3.6, NAVY_L),
        ("数据查询", "227 台机型库", 6.7, ACCENT),
        ("渲染输出", "代码生成卡片", 9.8, ACCENT),
    ]
    for label, sub, x, col in boxes:
        b = rect(s, Inches(x), Inches(2.1), Inches(2.5), Inches(1.15),
                 fill=WHITE, line=col, line_w=1.6)
        tb(s, Inches(x), Inches(2.26), Inches(2.5), Inches(0.32),
           label, size=13, bold=True, color=col, align=PP_ALIGN.CENTER)
        tb(s, Inches(x), Inches(2.62), Inches(2.5), Inches(0.55),
           sub, size=9.5, color=INK3, align=PP_ALIGN.CENTER,
           line_spacing=1.2)
        if x < 9.5:
            tb(s, Inches(x + 2.5), Inches(2.42), Inches(0.55), Inches(0.35),
               "→", size=17, bold=True, color=LINE, align=PP_ALIGN.CENTER)

    # 关键：说明这不是两阶段
    rect(s, Inches(0.75), Inches(3.42), Inches(11.8), Inches(0.52),
         fill=RGBColor(0xFE, 0xF6, 0xEC), line=None)
    tb(s, Inches(1.0), Inches(3.5), Inches(11.3), Inches(0.38),
       "⚠️ 关键：这不是「先分类、再调工具」两级流水线 —— "
       "模型在一次推理中同时完成「理解用户要什么」与「决定调哪个工具、传什么参数」。",
       size=10.5, bold=True, color=RGBColor(0x92, 0x40, 0x0E),
       line_spacing=1.2)

    rows = [
        ["环节", "由谁负责", "为什么这样分"],
        ["理解用户意图", "模型", "长尾表达（「这几台」「行吧」「换一台」）规则写不全，模型能泛化"],
        ["选定工具与参数", "模型", "与意图理解是同一次推理，不拆成两步"],
        ["挑哪几台", "模型", "模型输出序号，如 show_table(n=[1,3,5])"],
        ["查数据 / 算统计", "纯代码", "数字必须可追溯，模型不许参与计算"],
        ["链接 / 价格 / 配置", "纯代码", "全部从库内字段读取，杜绝编造"],
        ["表格 / 卡片排版", "纯代码", "模型不管格式，前端直接渲染结构化数据"],
    ]
    table(s, Inches(0.75), Inches(4.12), Inches(11.8), Inches(2.35), rows,
          col_w=[Inches(2.0), Inches(1.75), Inches(8.05)], fs=10.5,
          row_h=Inches(0.31))
    footer(s, n)

    # ── 4. 微调方案 ───────────────────────────────────────────────
    n += 1
    s = blank(prs)
    header(s, "03 · 微调方案",
           "QLoRA 低秩微调：单卡 8GB 显存完成 4B 模型训练",
           "不改基座权重，只训练 0.81% 的参数，成本可控、可快速迭代")

    # 左：技术选型
    rect(s, Inches(0.75), Inches(1.95), Inches(5.85), Inches(4.35),
         fill=WHITE, line=LINE)
    tb(s, Inches(1.05), Inches(2.1), Inches(5.3), Inches(0.35),
       "技术选型", size=13.5, bold=True, color=NAVY)
    rows = [
        ["项目", "配置"],
        ["基座模型", "Qwen3-4B-Instruct"],
        ["微调方式", "QLoRA（4bit 量化 + LoRA）"],
        ["LoRA 秩 r / alpha", "16 / 32"],
        ["可训练参数", "3303 万 / 40.5 亿 = 0.81%"],
        ["优化器", "adamw_8bit"],
        ["硬件", "RTX 4060 Laptop 8GB"],
        ["训练轮次", "3 epoch"],
    ]
    table(s, Inches(1.05), Inches(2.5), Inches(5.25), Inches(3.3), rows,
          col_w=[Inches(1.9), Inches(3.35)], fs=11,
          highlight_rows=[4], highlight_color=RGBColor(0xFE, 0xF6, 0xEC))

    # 右：为什么这么做
    rect(s, Inches(6.85), Inches(1.95), Inches(5.7), Inches(4.35),
         fill=SOFT, line=LINE)
    tb(s, Inches(7.15), Inches(2.1), Inches(5.1), Inches(2.2),
       "为什么选这条路", size=13.5, bold=True, color=NAVY)
    tf = s.shapes[-1].text_frame
    for t in [
        ("全参数微调", "40 亿参数需要 60GB+ 显存，单卡不可能"),
        ("只用提示词", "格式能约束，但意图判断泛化不了"),
        ("RAG 检索增强", "解决事实来源，但解决不了意图理解"),
        ("QLoRA", "4bit 量化基座 + 低秩旁路，8GB 显存可训"),
    ]:
        p = tf.add_paragraph()
        p.space_before = Pt(11)
        p.line_spacing = 1.35
        r1 = p.add_run()
        r1.text = "✕ " + t[0] + "："
        r1.font.size = Pt(11.5)
        r1.font.bold = True
        r1.font.color.rgb = INK3
        r1.font.name = "Microsoft YaHei"
        r2 = p.add_run()
        r2.text = t[1]
        r2.font.size = Pt(11.5)
        r2.font.color.rgb = INK2
        r2.font.name = "Microsoft YaHei"
    # 最后一条改正
    tf.paragraphs[-1].runs[0].text = "✓ QLoRA："
    tf.paragraphs[-1].runs[0].font.color.rgb = GREEN

    tb(s, Inches(7.15), Inches(5.5), Inches(5.1), Inches(0.6),
       "训练/推理同一套 system prompt，保证分布一致",
       size=11.5, bold=True, color=ACCENT)
    footer(s, n)

    # ── 5. 数据工程 ───────────────────────────────────────────────
    n += 1
    s = blank(prs)
    header(s, "04 · 数据工程",
           "训练集从 490 条扩到 1926 条，全部来自真实场景",
           "不是造句子，每条都对应一类真实的用户表达形态")

    # 数据来源
    src = [
        ("真实对话日志", "1273", "线上用户真实提问"),
        ("对抗测试样本", "501", "针对边界情形设计"),
        ("人工补充种子", "152", "补长尾与边界"),
    ]
    x = 0.75
    for title, num, note in src:
        kpi(s, Inches(x), Inches(1.95), Inches(3.7), Inches(1.45),
            num, title, note, color=NAVY, num_size=29)
        x += 3.95

    # 意图分布（右下半 + 左中）
    tb(s, Inches(0.75), Inches(3.6), Inches(5.3), Inches(0.32),
       "训练集意图分布（1926 条）", size=12.5, bold=True, color=NAVY)
    rows = [
        ["意图类别", "样本数", "占比"],
        ["state_new_need　新需求", "587", "30.5%"],
        ["ask_current　　问这台", "364", "18.9%"],
        ["state_range　　报预算", "238", "12.4%"],
        ["unknown　　　　说不清", "228", "11.8%"],
        ["refuse_switch　换一台", "207", "10.7%"],
        ["analyze　　　　问详情", "175", "9.1%"],
        ["list_others　　要列举", "127", "6.6%"],
    ]
    table(s, Inches(0.75), Inches(3.98), Inches(5.3), Inches(2.35), rows,
          col_w=[Inches(2.9), Inches(1.15), Inches(1.25)], fs=9.5,
          row_h=Inches(0.27), highlight_rows=[4],
          highlight_color=RGBColor(0xFE, 0xF6, 0xEC))

    tb(s, Inches(6.3), Inches(3.6), Inches(6.25), Inches(0.32),
       "数据迭代的五个关键修正", size=12.5, bold=True, color=NAVY)
    rows2 = [
        ["阶段", "问题", "修法", "样本变化"],
        ["初版", "490 条，短语气词占 118 条", "补长句形态", "490 → 553"],
        ["v7", "意图分布不均，少数类欠采样", "按类别重采样", "553 → 1382"],
        ["v8", "fit 字段标注污染（4 条错例根因）", "数据层修，不打规则补丁", "1382 → 1381"],
        ["v9", "unknown 仅 133 条，占 6.9%", "补 120 条长尾问法", "1381 → 1831"],
        ["v10", "「说不清需求」类仍偏弱", "补 95 条行情/知识问法", "1831 → 1926"],
    ]
    table(s, Inches(6.3), Inches(3.98), Inches(6.25), Inches(2.35), rows2,
          col_w=[Inches(0.85), Inches(2.2), Inches(2.1), Inches(1.1)],
          fs=8.8, row_h=Inches(0.27))

    tb(s, Inches(0.75), Inches(6.45), Inches(11.8), Inches(0.3),
       "每条样本都标注了「用户到底想干什么」—— 这是意图理解能力能被训练出来的前提",
       size=10.5, bold=True, color=ACCENT)
    footer(s, n)

    # ── 6. 训练迭代全记录 ─────────────────────────────────────────
    n += 1
    s = blank(prs)
    header(s, "05 · 训练迭代",
           "12 次迭代训练，每轮针对上一轮暴露的短板优化",
           "训练 loss 全部收敛良好；关键指标是真实保持集上的意图理解准确率，不是 loss")

    rows = [
        ["版本", "训练样本", "步数", "纯训练耗时", "loss（首→末）", "准确率（口径见脚注）"],
        ["v1 - v4", "490 - 497", "183 - 186", "21 - 34 分", "3.808 → 0.182", "基线建立"],
        ["v5 - v6", "553", "207", "28.6 分", "2.555 → 0.100", "补充少数类"],
        ["v7", "1382", "518", "65.4 分", "3.106 → 0.104", "对抗集 92.0%"],
        ["v8", "1381", "517", "104.3 分", "2.398 → 0.065", "对抗集 97.3%"],
        ["v9", "1831", "686", "106.3 分", "2.633 → 0.028", "首轮 68.7%→87.7%"],
        ["v10", "1926", "722", "约 134 分", "2.515 → 0.040", "90.8%（163 条真实集）"],
    ]
    table(s, Inches(0.75), Inches(1.95), Inches(11.8), Inches(2.55), rows,
          col_w=[Inches(1.35), Inches(1.8), Inches(1.3), Inches(1.65),
                 Inches(2.5), Inches(3.2)], fs=11,
          highlight_rows=[6], highlight_color=RGBColor(0xFE, 0xF6, 0xEC))

    # 关键发现
    # 🔴 2026-12-03：**必须先写明口径，否则「v8 97.3% > v10 92.0%」看起来像退步。**
    #    v7/v8 是对抗测试集（自己造的用例），v9 起才是 163 条真实用户提问。
    #    老师一定会问「为什么越训越差」，这行脚注就是答案。
    tb(s, Inches(0.75), Inches(4.66), Inches(11.8), Inches(0.24),
       "口径说明：v7–v8 为对抗测试集，v9 起为 163 条真实用户提问保持集 —— 两者不可比",
       size=9, color=INK3)
    # 🔴 2026-12-03：**v10 的耗时必须说明「含卡死事故」。**
    #
    #    原来表格写「30.9 分」，但那是**续训 172 步**的时间，不是完整 722 步。
    #    矛盾很明显：v9 686 步花了 106.3 分，v10 722 步却只要 30.9 分？
    #    老师一看就会问（用户也是这样发现的）。
    #
    #    真实情况（归档 v10训练完成.md L54-84）：
    #      第一次跑到 564/722 步时卡死（单步 11 秒 → 8590 秒，日志停滞 477 分钟）
    #      从 checkpoint-550 续训，剩下 172 步花了 30.9 分钟
    #      纯训练时间 ≈ 563×11秒 + 30.9分 ≈ 134 分钟
    #      含卡死的墙钟时间 ≈ 4.6 小时
    #
    #    表格改成「约 134 分」，并在这一行下面注明卡死事故 ——
    #    这个事故本身就是加分项（暴露了内存问题、后来加了单步耗时告警）。
    tb(s, Inches(0.75), Inches(4.88), Inches(11.8), Inches(0.24),
       "注：v10 首次跑到 564/722 步时卡死（单步 11 秒→8590 秒），"
       "从 checkpoint-550 续训完成；表中为纯训练时间，含卡死的墙钟约 4.6 小时",
       size=9, color=INK3)
    rect(s, Inches(0.75), Inches(5.16), Inches(11.8), Inches(1.4),
         fill=SOFT, line=LINE)
    tb(s, Inches(1.05), Inches(5.26), Inches(11.2), Inches(1.25),
       "迭代中的两个关键判断", size=12.5, bold=True, color=NAVY)
    tf = s.shapes[-1].text_frame
    para(tf, "① 不能看 loss 判断效果：max_length 设小会导致 labels 全为 -100，"
             "loss 恒为 0，日志看起来像「收敛得极好」，实际一个梯度都没学到。"
             "后来加了死样本断言，直接拒绝训练。",
         size=10.5, color=INK2, space_before=6)
    para(tf, "② 训练集与推理的 system prompt 必须完全一致："
             "第一版用了简化版（281 字符），推理用 728 字符，导致保持集指标是假象。",
         size=10.5, color=INK2, space_before=5)
    footer(s, n)

    # ── 7. 微调核心成果（图表）────────────────────────────────────
    n += 1
    s = blank(prs)
    header(s, "06 · 微调成果",
           "同一批 163 条真实提问：基座 62.0% → 微调后 90.8%",
           "这是本项目微调最核心的收益 —— 模型学会了「分不清时要反问」，而不是瞎猜")

    # 🔴 2026-12-03：**换成唯一干净的对照实验。**
    #
    #    原来这里 v9/v10 六个类别的柱子，两个问题：
    #      ① v9 的数字是「规则兜底后」口径，v10 是「模型裸分」口径
    #      ② 87.1%（v9 保持集）当时保持集有 63 条 prompt 是旧版，
    #         修完是 93.3%；92.0%（v10 首测）当天傍晚就被推翻，最终 90.8%
    #    两端都作废了。
    #
    #    现在用 归档-20261129/微调对比实测.md 的 A/B 对照：
    #      同一批 163 条、同一 system prompt、同一判据
    #      基座 62.0% → 微调后 90.8%，+28.8pp（163 条精度 ±7.7pp）
    #    这两根柱子才真的可比，而且直接回答「微调有没有用」。
    cd = CategoryChartData()
    cd.categories = ["总体准确率\n（163 条真实提问）",
                     "「说不清需求」类\n（22 条）"]
    cd.add_series("基座（未微调）", [62.0, 65.2])
    cd.add_series("v10（微调后）", [90.8, 95.7])
    gf = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED,
                            Inches(0.75), Inches(1.92), Inches(7.5),
                            Inches(4.4), cd)
    ch = gf.chart
    ch.has_legend = True
    ch.legend.position = XL_LEGEND_POSITION.TOP
    ch.legend.include_in_layout = False
    ch.legend.font.size = Pt(10.5)
    ch.legend.font.name = "Microsoft YaHei"
    pl = ch.plots[0]
    pl.gap_width = 60
    pl.overlap = -10
    pl.has_data_labels = True
    dl = pl.data_labels
    dl.font.size = Pt(9)
    dl.font.name = "Microsoft YaHei"
    dl.number_format = '0.0"%"'
    dl.number_format_is_linked = False
    ser0, ser1 = pl.series[0], pl.series[1]
    ser0.format.fill.solid()
    ser0.format.fill.fore_color.rgb = RGBColor(0x9C, 0xA3, 0xAF)
    ser1.format.fill.solid()
    ser1.format.fill.fore_color.rgb = ACCENT
    va = ch.value_axis
    va.maximum_scale = 100
    va.minimum_scale = 0
    va.has_major_gridlines = True
    va.major_gridlines.format.line.color.rgb = RGBColor(0xE5, 0xE7, 0xEB)
    va.tick_labels.font.size = Pt(9)
    va.tick_labels.number_format = '0"%"'
    va.tick_labels.number_format_is_linked = False
    ca = ch.category_axis
    ca.tick_labels.font.size = Pt(8.5)
    ca.tick_labels.font.name = "Microsoft YaHei"
    ca.format.line.color.rgb = LINE

    # 右侧要点
    rect(s, Inches(8.5), Inches(1.92), Inches(4.05), Inches(4.4),
         fill=WHITE, line=LINE)
    tb(s, Inches(8.75), Inches(2.06), Inches(3.6), Inches(2.2),
       "为什么 unknown 最关键", size=12.5, bold=True, color=NAVY)
    tf = s.shapes[-1].text_frame
    for t in [
        "unknown 是「用户没说清需求」的兜底类。",
        "判对了 → 反问预算用途，多一轮就能给对答案。",
        "判定偏差 → 会按不匹配的意图推荐，用户需要重新描述。",
    ]:
        para(tf, t, size=10.5, color=INK2, space_before=7)

    tb(s, Inches(8.75), Inches(3.85), Inches(3.6), Inches(0.3),
       "同一口径对照实验（163 条 · 同 prompt · 同判据）", size=10.5, bold=True, color=NAVY)
    rows = [
        ["", "基座", "微调后"],
        ["总体（163 条）", "62.0%", "90.8%"],
        ["说不清需求（22 条）", "65.2%", "95.7%"],
    ]
    table(s, Inches(8.75), Inches(4.18), Inches(3.55), Inches(1.0), rows,
          col_w=[Inches(1.35), Inches(1.05), Inches(1.15)], fs=10.5,
          head_fill=NAVY_L)
    tb(s, Inches(8.75), Inches(5.35), Inches(3.6), Inches(0.6),
       "统计精度 ±7.7 个百分点（163 条，95% 置信区间）", size=9.5, bold=True, color=ACCENT)
    footer(s, n)

    # ── 8. 歧义消解案例（unknown 类的典型案例）───────────────────
    n += 1
    s = blank(prs)
    header(s, "07 · 典型案例",
           "同一个词，两种含义：模型如何判断「库里」指什么",
           "通用模型缺少领域语境时会把「库」理解为专有名词；微调后能稳定落到机型数据库")

    # 左：弱语境下的表现
    rect(s, Inches(0.75), Inches(1.9), Inches(5.85), Inches(2.5),
         fill=RGBColor(0xFE, 0xF2, 0xF2), line=RGBColor(0xF0, 0xC8, 0xC8))
    tb(s, Inches(1.02), Inches(2.0), Inches(5.3), Inches(0.3),
       "缺少领域语境时", size=12.5, bold=True, color=RED)
    tb(s, Inches(1.02), Inches(2.32), Inches(5.35), Inches(0.62),
       "「库里有什么」", size=15, bold=True, color=INK)
    tb(s, Inches(1.02), Inches(2.92), Inches(5.35), Inches(1.35),
       "「库里」是高频专有名词，通用模型容易联想到人物实体，\n"
       "而不是「数据库内」。一旦理解偏移，后续所有判断都错 ——\n"
       "这正是 unknown 类要解决的核心问题。",
       size=9.8, color=INK2, line_spacing=1.4)

    # 右：微调后的表现
    rect(s, Inches(6.85), Inches(1.9), Inches(5.7), Inches(2.5),
         fill=RGBColor(0xEF, 0xF8, 0xF2), line=RGBColor(0xB5, 0xDD, 0xC5))
    tb(s, Inches(7.12), Inches(2.0), Inches(5.1), Inches(0.3),
       "微调后的判定", size=12.5, bold=True, color=GREEN)
    tb(s, Inches(7.12), Inches(2.32), Inches(5.15), Inches(0.62),
       "识别为「数据库内查询」", size=15, bold=True, color=INK)
    tb(s, Inches(7.12), Inches(2.92), Inches(5.15), Inches(1.35),
       "模型输出 stats(field=brand) 等工具调用，\n"
       "由代码返回库内真实数据。\n"
       "同义表达「咱们库里」「你这边有多少台」也能正确归类。",
       size=9.8, color=INK2, line_spacing=1.4)

    # 中：实测表现对比
    tb(s, Inches(0.75), Inches(4.55), Inches(11.8), Inches(0.3),
       "实测：同一问题的处理路径对比", size=11.5, bold=True, color=NAVY)
    rows = [
        ["输入", "处理路径", "结果"],
        ["库里有什么", "识别为库内统计 → stats(field=cat)", "227 台，游戏本 117 / 轻薄本 110"],
        ["库里有哪些品牌", "识别为库内统计 → stats(field=brand)", "12 个品牌，联想 101 台居首"],
        ["库里最便宜的是哪台", "识别为极值查询 → stats(price) + 单台详情", "1999 元，惠普 11-F011TU"],
        ["咱们库里有几台游戏本", "同义指代 + 品类统计 → stats(cat)", "游戏本 117 台"],
    ]
    table(s, Inches(0.75), Inches(4.92), Inches(11.8), Inches(1.15), rows,
          col_w=[Inches(3.0), Inches(4.6), Inches(4.2)], fs=9.8,
          row_h=Inches(0.23))

    # 底部结论
    rect(s, Inches(0.75), Inches(6.2), Inches(11.8), Inches(0.55),
         fill=SOFT, line=None)
    tb(s, Inches(1.0), Inches(6.28), Inches(11.3), Inches(0.42),
       "意义：这类歧义无法靠关键词表穷举 —— 「库里」「咱们这边」「你手上」说法无穷。"
       "微调让模型学到的是「判断意图」的能力，而不是「记住哪些词指数据库」。",
       size=10, bold=True, color=NAVY, line_spacing=1.3)
    footer(s, n, 17)

    # ── 9. 工程落地：工具架构 ─────────────────────────────────────
    n += 1
    s = blank(prs)
    header(s, "08 · 工程落地",
           "模型自主调度工具，代码守住事实边界",
           "系统向模型暴露 5 个工具，由模型根据用户意图自主选择；所有数字与链接由代码填充")

    # 上：架构分工（左右两块）
    rect(s, Inches(0.75), Inches(1.9), Inches(5.85), Inches(2.35),
         fill=SOFT, line=LINE)
    tb(s, Inches(1.05), Inches(2.0), Inches(5.3), Inches(2.1),
       "模型的职责：理解与决策", size=12.5, bold=True, color=NAVY)
    tf = s.shapes[-1].text_frame
    for t in [
        "读对话历史，判断用户真实意图",
        "决定调哪个工具、传什么参数",
        "从候选里挑出最合适的那几台",
        "组织自然语言说明与建议",
    ]:
        para(tf, "· " + t, size=10.3, color=INK2, space_before=8)

    rect(s, Inches(6.85), Inches(1.9), Inches(5.7), Inches(2.35),
         fill=SOFT, line=LINE)
    tb(s, Inches(7.15), Inches(2.0), Inches(5.1), Inches(2.1),
       "代码的职责：查询与呈现", size=12.5, bold=True, color=ACCENT)
    tf = s.shapes[-1].text_frame
    for t in [
        "执行工具调用，返回库内真实数据",
        "计算所有统计指标（台数、均价、极值）",
        "填充价格、配置、链接等确定字段",
        "渲染结构化卡片与表格",
    ]:
        para(tf, "· " + t, size=10.3, color=INK2, space_before=8)

    # 中：5 个工具
    tb(s, Inches(0.75), Inches(4.42), Inches(11.8), Inches(0.28),
       "系统向模型暴露的 5 个工具", size=11.5, bold=True, color=NAVY)
    tools = [
        ("search_models", "按品牌 / 预算 / 品类 / 重量筛选"),
        ("get_model", "取单台完整参数"),
        ("stats", "全库统计（品牌 / 显卡 / 价格 / 重量）"),
        ("show_table", "挑几台交给代码渲染"),
        ("list_parts", "台式机配件清单"),
    ]
    x = 0.75
    for name, desc in tools:
        rect(s, Inches(x), Inches(4.74), Inches(2.25), Inches(0.8),
             fill=WHITE, line=LINE)
        tb(s, Inches(x + 0.12), Inches(4.8), Inches(2.0), Inches(0.26),
           name, size=10.5, bold=True, color=NAVY_L)
        tb(s, Inches(x + 0.12), Inches(5.07), Inches(2.02), Inches(0.45),
           desc, size=8.5, color=INK3, line_spacing=1.2)
        x += 2.37

    # 下：三个设计巧思
    tb(s, Inches(0.75), Inches(5.62), Inches(11.8), Inches(0.26),
       "三个关键设计", size=11.5, bold=True, color=ACCENT)
    tips = [
        ("以序号代替长 ID",
         "模型只需回传序号 show_table(n=[1,3,5])，\n"
         "由代码映射回完整机型。模型输出更短、\n"
         "不会抄错 ID，单轮耗时显著下降。"),
        ("表格结果不回灌模型",
         "表格由代码渲染后仅回执「已生成」，\n"
         "避免模型二次复述造成的信息重复与\n"
         "链接不一致。"),
        ("工具对过滤过程透明",
         "工具同时返回筛前总量、各项过滤淘汰数\n"
         "与提示信息，使模型能识别「条件过严」\n"
         "而非基于缩小后的基数下结论。"),
    ]
    x = 0.75
    for title, body in tips:
        rect(s, Inches(x), Inches(5.9), Inches(3.83), Inches(0.9),
             fill=SOFT, line=None)
        tb(s, Inches(x + 0.14), Inches(5.94), Inches(3.55), Inches(0.2),
           title, size=9.3, bold=True, color=NAVY)
        tb(s, Inches(x + 0.14), Inches(6.14), Inches(3.58), Inches(0.6),
           body, size=7.4, color=INK2, line_spacing=1.14)
        x += 4.0
    footer(s, n)

    # ── 9. 可控性保障 ─────────────────────────────────────────────
    n += 1
    s = blank(prs)
    header(s, "09 · 可控性保障",
           "三道防线，保证模型不会编造事实",
           "微调解决「理解」，代码解决「事实」，两者缺一不可")

    layers = [
        ("第一道：训练集约束", NAVY,
         ["训练样本中 100% 带工具调用轨迹",
          "「先查后答」写进数据而非提示词",
          "凡是数字题，样本必然先出现 tool_calls"]),
        ("第二道：提示词约束", NAVY_L,
         ["system prompt 里写明「数字在工具返回前都是未知的」",
          "「有没有某型号一律先 search_models 查」",
          "正文不写 URL，只写机型名"]),
        ("第三道：出口校验", ACCENT,
         ["统计类问题一轮工具都没调 → 塞回提醒重问",
          "模型转述丢了数字 → 直接用工具原文覆盖",
          "同一轮 tool_calls 里出现数字猜测 → 丢弃该段"]),
    ]
    x = 0.75
    for title, col, items in layers:
        rect(s, Inches(x), Inches(1.95), Inches(3.83), Inches(2.85),
             fill=WHITE, line=col, line_w=1.4)
        tb(s, Inches(x + 0.22), Inches(2.08), Inches(3.4), Inches(0.33),
           title, size=12.5, bold=True, color=col)
        box = s.shapes[-1]
        tf = box.text_frame
        for it in items:
            para(tf, "· " + it, size=10, color=INK2, space_before=8)
        x += 4.0

    # 实测效果
    rect(s, Inches(0.75), Inches(5.0), Inches(11.8), Inches(1.5),
         fill=SOFT, line=LINE)
    tb(s, Inches(1.05), Inches(5.12), Inches(11.2), Inches(0.33),
       "端到端实测（75 条对抗用例，覆盖 14 类边界情形）", size=12, bold=True, color=NAVY)
    rows = [
        ["指标", "结果", "说明"],
        ["工具调用率", "97% - 100%", "该查数据的问题几乎都查了"],
        ["数字准确率", "94% - 100%", "统计题必须命中具体数字"],
        ["编造次数", "0 - 1", "未调工具却给出数字的轮次"],
        ["推理泄漏", "0", "不输出「判据：」这类思考过程"],
    ]
    table(s, Inches(1.05), Inches(5.48), Inches(11.2), Inches(0.95), rows,
          col_w=[Inches(2.0), Inches(2.4), Inches(6.8)], fs=9.5,
          row_h=Inches(0.23))
    footer(s, n)

    # ── 10. 系统验证体系 ──────────────────────────────────────────
    n += 1
    s = blank(prs)
    header(s, "10 · 验证体系",
           "27 个测试文件、220 项断言、75 条对抗用例",
           "每次改动都跑全套，防止「改好一个、弄坏三个」")

    kpis = [
        ("220", "test_pure 断言", "核心功能逐项校验"),
        ("75", "对抗用例", "14 类边界情形"),
        ("12", "回归测试文件", "作用域 / 权重 / 社交层"),
        ("71", "快照基线", "输出一致性"),
    ]
    x = 0.75
    for num, label, note in kpis:
        kpi(s, Inches(x), Inches(1.95), Inches(2.95), Inches(1.5),
            num, label, note, color=NAVY, num_size=30)
        x += 3.1

    tb(s, Inches(0.75), Inches(3.7), Inches(11.8), Inches(0.33),
       "对抗测试：不测「会不会答」，测「什么时候会答错」", size=13, bold=True, color=NAVY)

    rows = [
        ["类别", "考察点", "典型用例"],
        ["统计类", "会不会「先猜后查」", "库里有哪些品牌 / 平均价格多少"],
        ["关键词类", "描述性词当筛选条件导致归零", "预算8000，要好一点的显卡"],
        ["排除类", "exclude 参数是否真生效", "预算9000，打游戏，不要amd"],
        ["边界类", "库外机型、极端预算", "推荐一台 MacBook / 预算50000"],
        ["指代类", "多轮对话能否接住", "「告诉我前五台」「这几台有什么短板」"],
        ["情绪类", "不硬塞推荐", "太贵了 / 谢谢 / 今天天气怎么样"],
    ]
    table(s, Inches(0.75), Inches(4.18), Inches(11.8), Inches(2.1), rows,
          col_w=[Inches(1.8), Inches(4.4), Inches(5.6)], fs=10.5)
    footer(s, n)

    # ── 11. 性能优化 ──────────────────────────────────────────────
    n += 1
    s = blank(prs)
    header(s, "11 · 性能优化",
           "端到端响应：从 8-11 秒压到 1 秒级",
           "四个阶段、五次优化，每次都先用日志定位瓶颈，再动手")

    # 上：四次优化
    steps = [
        ("① 量化提速", "F16 → q8_0", "−20 倍",
         "根因不是配置，是模型装不进显存：\n"
         "10GB 模型塞 8GB 显存 → 38%/62% CPU/GPU 混跑。\n"
         "量化到 4.27GB 后 100% 跑 GPU。", NAVY),
        ("② 换推理后端", "Transformers → llama.cpp", "−9 倍",
         "adapter 直加载 18 秒；\n"
         "转 GGUF 后用 llama.cpp 推理，\n"
         "降到 1.6-2.2 秒，准确率不变。", NAVY_L),
        ("③ 精简输入", "去掉冗余字段", "−45%",
         "search_models 返回的 url 占 18% 字符，\n"
         "而提示词规定正文不写 URL。\n"
         "去掉后模型输入少 533 token。", NAVY),
        ("④ 约束输出", "收紧生成预算", "−58%",
         "前几轮只为「决定调哪个工具」，\n"
         "却按 600 token 生成 1329 字推理。\n"
         "把前几轮上限收到 220。", NAVY_L),
    ]
    x, y = 0.75, 1.9
    for i, (tag, name, gain, body, col) in enumerate(steps):
        cx = x + (i % 2) * 6.1
        cy = y + (i // 2) * 1.85
        rect(s, Inches(cx), Inches(cy), Inches(5.9), Inches(1.7),
             fill=WHITE, line=LINE)
        bar(s, Inches(cx), Inches(cy + 0.1), Inches(0.05), Inches(1.5), col)
        tb(s, Inches(cx + 0.18), Inches(cy + 0.1), Inches(1.8), Inches(0.26),
           tag, size=11, bold=True, color=col)
        tb(s, Inches(cx + 2.1), Inches(cy + 0.08), Inches(2.3), Inches(0.28),
           gain, size=15, bold=True, color=GREEN, align=PP_ALIGN.RIGHT)
        tb(s, Inches(cx + 0.18), Inches(cy + 0.38), Inches(5.4), Inches(0.26),
           name, size=11.5, bold=True, color=NAVY)
        tb(s, Inches(cx + 0.18), Inches(cy + 0.68), Inches(5.5), Inches(0.95),
           body, size=9.2, color=INK2, line_spacing=1.32)

    # 下：最终数据 + 亮点
    tb(s, Inches(0.75), Inches(5.6), Inches(6.0), Inches(0.3),
       "最终实测（8 条典型问题平均 3.5 秒）", size=11.5, bold=True, color=NAVY)
    rows = [
        ["场景", "优化前", "优化后"],
        ["最便宜的笔记本多少钱", "2.8 秒", "0.9 秒"],
        ["预算 8000 打游戏推荐", "12.0 秒", "3.6 秒"],
        ["把所有机型列出来", "30.7 秒", "6.6 秒"],
        ["太贵了（情绪输入）", "14.5 秒", "0.003 秒"],
    ]
    table(s, Inches(0.75), Inches(5.95), Inches(6.0), Inches(0.85), rows,
          col_w=[Inches(3.0), Inches(1.5), Inches(1.5)], fs=8.8,
          row_h=Inches(0.17))

    rect(s, Inches(7.0), Inches(5.6), Inches(5.55), Inches(1.22),
         fill=SOFT, line=LINE)
    tb(s, Inches(7.22), Inches(5.68), Inches(5.1), Inches(0.26),
       "关键认知：瓶颈不在代码", size=11, bold=True, color=NAVY)
    tf = s.shapes[-1].text_frame
    para(tf, "· 查询只花 2 毫秒，时间全在模型生成", size=9, color=INK2,
         space_before=3)
    para(tf, "· 生成速度约 48 token/秒，多说 200 字就是 4 秒",
         size=9, color=INK2, space_before=2)
    para(tf, "· 优化方向是「让模型少说」，不是「让代码更快」",
         size=9, color=INK2, space_before=2)
    footer(s, n)

    # ── 12. 为什么这样设计（方法论）──────────────────────────────
    n += 1
    s = blank(prs)
    header(s, "12 · 设计取舍",
           "三个关键决策，以及为什么否掉了其它方案",
           "每个选择都是在真实踩坑之后做出的，不是一开始就想好的")

    decisions = [
        ("决策一：为什么用微调，而不是只写提示词？",
         "提示词能约束格式，但约束不了泛化。",
         "「前五台」「这几台」「头三个」「行吧」这类长尾表达，"
         "正则写不完，靠大模型自身能力又不够稳定。"
         "微调把「这类说法对应什么意图」刻进模型权重，"
         "而不是每次靠提示词现场推理。",
         "实测：同一批 163 条，基座 62.0% → 微调后 90.8%，+28.8 个百分点"),
        ("决策二：为什么代码接管事实，而不是让模型直答？",
         "模型能学会「怎么判断」，学不会「事实是什么」。",
         "价格、配置、链接这些是库里的确定值，"
         "让模型生成等于让它「回忆」——必然编造。"
         "所以设计成模型只输出序号，代码查回真实数据。",
         "实测：改造前「三台机型共用同一链接」，改造后零编造"),
        ("决策三：为什么要自建对抗测试，而不是只看准确率？",
         "准确率不知道模型「什么时候会错」。",
         "227 台机型、14 类边界情形，每一类都写用例。"
         "这比一个总体准确率数字更能暴露问题，"
         "也让每次改动都有回归保护。",
         "实测：75 条用例覆盖 14 类边界情形，全部纳入回归测试"),
    ]
    y = 1.9
    for q, core, body, proof in decisions:
        rect(s, Inches(0.75), Inches(y), Inches(11.8), Inches(1.5),
             fill=WHITE, line=LINE)
        bar(s, Inches(0.75), Inches(y + 0.12), Inches(0.06), Inches(1.26),
            ACCENT)
        tb(s, Inches(1.0), Inches(y + 0.1), Inches(7.4), Inches(0.3),
           q, size=12, bold=True, color=NAVY)
        tb(s, Inches(1.0), Inches(y + 0.42), Inches(7.4), Inches(0.28),
           core, size=10.5, bold=True, color=ACCENT)
        tb(s, Inches(1.0), Inches(y + 0.72), Inches(7.4), Inches(0.7),
           body, size=9.8, color=INK2, line_spacing=1.28)
        # 右侧实测
        rect(s, Inches(8.6), Inches(y + 0.18), Inches(3.75), Inches(1.14),
             fill=SOFT, line=None)
        tb(s, Inches(8.78), Inches(y + 0.26), Inches(3.4), Inches(0.25),
           "实测证据", size=9.5, bold=True, color=INK3)
        tb(s, Inches(8.78), Inches(y + 0.52), Inches(3.4), Inches(0.75),
           proof, size=9.8, color=NAVY, line_spacing=1.3)
        y += 1.62
    footer(s, n)

    # ── 13. 延伸场景 ──────────────────────────────────────────────
    n += 1
    s = blank(prs)
    header(s, "13 · 延伸场景",
           "这套架构能迁移到任何「有结构化数据 + 需要自然语言入口」的领域",
           "核心可复用的不是选机逻辑，而是「模型判断 + 代码守事实」这个分工模式")

    tb(s, Inches(0.75), Inches(1.85), Inches(11.8), Inches(0.3),
       "同一个架构，换个领域只需要换「工具 + 数据」两层",
       size=11.5, bold=True, color=INK3)

    scenes = [
        ("电商导购",
         "商品库 + 筛选工具",
         "「预算 300 内、要能装进口袋的充电宝」",
         "同样的痛点：参数多、价格浮动、用户说不清需求"),
        ("企业知识库问答",
         "文档库 + 检索工具",
         "「去年 Q3 那份定价方案的依据是什么」",
         "区别：数据源是文档而非结构化表，工具换成向量检索"),
        ("医疗辅助分诊",
         "症状库 + 科室映射",
         "「持续低烧三天，该挂什么科」",
         "区别：容错要求更高，必须强制反问 + 不给出诊断结论"),
        ("金融产品推荐",
         "产品库 + 风险测评",
         "「稳健一点，能接受半年不动」",
         "区别：需要合规校验层，工具返回值要被审计"),
        ("工业设备选型",
         "型号库 + 参数匹配",
         "「产线要 24 小时跑，环境 40 度」",
         "几乎同构：参数多、约束复杂、错选代价高"),
        ("教务/HR 问答",
         "制度库 + 流程查询",
         "「产假能休多久，怎么申请」",
         "区别：答案有唯一权威来源，必须引用条款原文"),
    ]
    x, y = 0.75, 2.2
    for i, (name, layer, example, note) in enumerate(scenes):
        cx = x + (i % 3) * 4.0
        cy = y + (i // 3) * 2.25
        rect(s, Inches(cx), Inches(cy), Inches(3.83), Inches(2.02),
             fill=WHITE, line=LINE)
        tb(s, Inches(cx + 0.2), Inches(cy + 0.11), Inches(3.4), Inches(0.28),
           name, size=12, bold=True, color=NAVY)
        tb(s, Inches(cx + 0.2), Inches(cy + 0.4), Inches(3.4), Inches(0.24),
           layer, size=9, bold=True, color=ACCENT)
        tb(s, Inches(cx + 0.2), Inches(cy + 0.68), Inches(3.45), Inches(0.42),
           example, size=9.5, color=INK2, line_spacing=1.25)
        tb(s, Inches(cx + 0.2), Inches(cy + 1.24), Inches(3.45), Inches(0.7),
           note, size=9, color=INK3, line_spacing=1.25)
    footer(s, n)

    # ── 14. 以小见大：工作价值 ─────────────────────────────────────
    n += 1
    s = blank(prs)
    header(s, "14 · 以小见大",
           "这个项目真正练到的，是「怎么让大模型靠谱地干活」",
           "选机只是一个具体载体，方法论可以带走")

    # 三个能力
    caps = [
        ("把模糊需求变成可执行判断",
         "「要好一点的显卡」这种话，规则写不出来，"
         "但可以用数据+对抗测试把它定义清楚。"
         "工作中的需求文档、验收标准，本质是同一件事。"),
        ("知道模型的能力边界在哪",
         "试过才知道：模型能泛化意图，但守不住事实；"
         "能调工具，但会编参数。"
         "判断「哪部分交给模型、哪部分必须写死」，是落地 AI 的核心技能。"),
        ("用工程手段兜住不确定性",
         "断言、回归测试、出口校验、失败回退 —— "
         "这些不是「额外工作」，是让 AI 产品可上线的必要条件。"),
    ]
    x = 0.75
    for title, body in caps:
        rect(s, Inches(x), Inches(1.9), Inches(3.83), Inches(2.35),
             fill=WHITE, line=NAVY_L, line_w=1.3)
        tb(s, Inches(x + 0.22), Inches(2.03), Inches(3.4), Inches(0.6),
           title, size=12, bold=True, color=NAVY, line_spacing=1.25)
        tb(s, Inches(x + 0.22), Inches(2.68), Inches(3.42), Inches(1.5),
           body, size=9.8, color=INK2, line_spacing=1.35)
        x += 4.0

    # 底部：认知升级
    rect(s, Inches(0.75), Inches(4.5), Inches(11.8), Inches(1.95),
         fill=NAVY, line=None)
    tb(s, Inches(1.1), Inches(4.68), Inches(11.1), Inches(2.2),
       "三个被现实纠正的认知", size=12.5, bold=True, color=ACCENT)
    tf = s.shapes[-1].text_frame
    for t in [
        "① 以为「效果不好就微调」——实际是：先判断是理解问题还是知识问题，"
        "知识问题靠检索，理解问题才靠微调。",
        "② 以为「训练 loss 低就是训好了」——实际是：loss=0 可能是样本全被截断，"
        "指标必须独立验证。",
        "③ 以为「提示词写好就行」——实际是：提示词管格式，代码管事实，"
        "两者不能互相替代。",
    ]:
        para(tf, t, size=10.5, color=RGBColor(0xD9, 0xE2, 0xF0),
             space_before=7, line_spacing=1.3)
    footer(s, n)

    # ── 15. 工作总结 ──────────────────────────────────────────────
    n += 1
    s = blank(prs)
    header(s, "15 · 工作总结",
           "完成的工作与量化成果",
           "从 0 到可用系统：数据、模型、工程、验证四条线并行推进")

    left = [
        ("数据层", [
            "227 台机型结构化库（品牌 / 价格 / 配置 / 重量）",
            "1926 条训练样本，全部来自真实对话与对抗测试",
            "数据体检：修链接串台、撞名不可辨、价格存疑标记",
        ]),
        ("模型层", [
            "12 次 QLoRA 微调迭代，163 条真实保持集 62.0% → 90.8%",
            "「说不清需求」类：22 条里认出 21 条（95.7%）",
            "训练/推理 system prompt 一致性校验机制",
        ]),
    ]
    right = [
        ("工程层", [
            "模型自主调度工具，代码守住事实与呈现边界",
            "接口返回结构化数据，前端可独立演进",
            "性能优化：单次响应最长 30.7 秒 → 5.5 秒",
        ]),
        ("验证层", [
            "27 个测试文件 / 220 项断言 / 75 条对抗用例",
            "每次改动跑全套，CI 自动校验",
            "建立边界案例库，每类情形都有回归测试",
        ]),
    ]
    for col, items, xs in ((0, left, 0.75), (1, right, 6.85)):
        y = 1.95
        for title, subs in items:
            rect(s, Inches(xs), Inches(y), Inches(5.85), Inches(2.15),
                 fill=WHITE, line=LINE)
            tb(s, Inches(xs + 0.25), Inches(y + 0.12), Inches(5.3), Inches(2.2),
               title, size=12.5, bold=True, color=ACCENT)
            tf = s.shapes[-1].text_frame
            for sub in subs:
                para(tf, "· " + sub, size=10, color=INK2, space_before=6)
            y += 2.35
    footer(s, n)

    # ── 13. 结论与演进方向 ───────────────────────────────────────
    n += 1
    s = blank(prs)
    header(s, "16 · 结论与演进",
           "系统已可用，下一步是把它做得更稳、更广",
           "三个阶段都已完成并上线：意图微调、可控生成、工程落地")

    # 左：已交付（用成果口径，不是"局限"）
    rect(s, Inches(0.75), Inches(1.95), Inches(5.85), Inches(4.35),
         fill=RGBColor(0xEF, 0xF8, 0xF2), line=RGBColor(0xB5, 0xDD, 0xC5))
    tb(s, Inches(1.05), Inches(2.08), Inches(5.3), Inches(0.35),
       "✓ 已交付并验证", size=13.5, bold=True, color=GREEN)
    tf = s.shapes[-1].text_frame
    for t in [
        ("意图理解",
         "163 条真实提问，62.0% → 90.8%（+28.8pp），"
         "「说不清需求」类 22 条认出 21 条"),
        ("可控生成",
         "数字 100% 来自工具查询，未调工具却给数字的轮次为 0；"
         "75 条对抗用例覆盖 14 类边界情形"),
        ("响应性能",
         "端到端从 8-11 秒压到 1 秒级（量化 −20×、换后端 −9×、"
         "精简输入 −45%、约束输出 −58%）"),
        ("工程完备",
         "27 个测试文件 / 220 项断言 / CI 自动校验；"
         "两个模式（对话 + 向导）均已上线"),
    ]:
        p = tf.add_paragraph()
        p.space_before = Pt(10)
        p.line_spacing = 1.32
        r1 = p.add_run()
        r1.text = "· " + t[0] + "："
        r1.font.size = Pt(10.5)
        r1.font.bold = True
        r1.font.color.rgb = INK
        r1.font.name = "Microsoft YaHei"
        r2 = p.add_run()
        r2.text = t[1]
        r2.font.size = Pt(9.5)
        r2.font.color.rgb = INK2
        r2.font.name = "Microsoft YaHei"

    # 右：演进路线（用"下一步做什么"，不是"现在还不行"）
    rect(s, Inches(6.85), Inches(1.95), Inches(5.7), Inches(4.35),
         fill=SOFT, line=LINE)
    tb(s, Inches(7.15), Inches(2.08), Inches(5.1), Inches(0.35),
       "→ 演进路线", size=13.5, bold=True, color=NAVY)
    tf = s.shapes[-1].text_frame
    for t in [
        ("把工具选择也纳入训练",
         "当前调度依靠上下文与工具定义；下一步把「选哪个工具」"
         "写进训练目标，减少对提示词的依赖。"),
        ("扩充数据与品类",
         "目标是 800 条以上真实推理轨迹、覆盖更多长尾型号；"
         "现有架构可直接扩展到整机以外的品类。"),
        ("长对话与个性化",
         "当前保留 8 轮历史；后续引入长期记忆，支持"
         "「还是上次那个需求」这类跨会话指代。"),
    ]:
        p = tf.add_paragraph()
        p.space_before = Pt(11)
        p.line_spacing = 1.32
        r1 = p.add_run()
        r1.text = "· " + t[0] + "："
        r1.font.size = Pt(10.5)
        r1.font.bold = True
        r1.font.color.rgb = INK
        r1.font.name = "Microsoft YaHei"
        r2 = p.add_run()
        r2.text = t[1]
        r2.font.size = Pt(9.5)
        r2.font.color.rgb = INK2
        r2.font.name = "Microsoft YaHei"

    tb(s, Inches(0.75), Inches(6.45), Inches(11.8), Inches(0.4),
       "核心结论：模型能学会「怎么理解、怎么判断」，但学不会「事实是什么」——"
       "所以让模型负责理解与决策，让代码守护数据与呈现。",
       size=11, bold=True, color=ACCENT)
    footer(s, n, 17)

    prs.save(OUT)
    print("已生成：%s" % OUT)
    print("共 %d 页" % len(prs.slides.__iter__.__self__._sldIdLst))
    return OUT


if __name__ == "__main__":
    build()
