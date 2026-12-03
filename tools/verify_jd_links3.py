# -*- coding: utf-8 -*-
"""修正关键词匹配：用「子串双向包含」，而不是整词相等。

## 之前为什么误判

产品名「雷克沙ARES（512GB）」的关键词被切成 ['雷克沙ARES', '512GB']，
而京东标题是「雷克沙（Lexar）512G SSD固态硬盘 ARES 战神系列」。

  · '雷克沙ARES' 不在标题里（标题中间插了「（Lexar）」）
  · '512GB' 也不在（标题写 '512G'）

两个都不命中 → 0% → 误判为「不对应」。

## 修法

把产品名和标题都拆成**更细的片段**，然后：
  · 任一方向子串包含即算命中
  · 再排除通用词（显卡/内存/固态…）

这样「雷克沙」命中「雷克沙（Lexar）」，「ARES」命中「ARES 战神系列」。
"""
import io
import json
import re
import sys
import time
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")

P = r"E:\电脑涨价分析\data\parts.json"
UA = ("Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) "
      "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.0 "
      "Mobile/15E148 Safari/604.1")

BLOCK_WORDS = ("京东验证", "验证码", "安全验证", "请稍后")

# 通用词：不用于判断是否对应
STOP = {
    "显卡", "内存", "固态", "硬盘", "台式机", "笔记本", "电源", "机箱",
    "散热", "散热器", "主板", "套装", "系列", "版", "内存条", "风扇",
    "游戏", "电竞", "专业", "旗舰", "版", "代",
}


def fetch_title(pid):
    u = "https://item.m.jd.com/product/%s.html" % pid
    try:
        req = urllib.request.Request(u, headers={
            "User-Agent": UA, "Referer": "https://www.jd.com/",
            "Accept-Language": "zh-CN,zh;q=0.9"})
        with urllib.request.urlopen(req, timeout=12) as r:
            body = r.read(100000).decode("utf-8", errors="ignore")
        m = re.search(r"<title>([^<]{2,150})</title>", body)
        return (m.group(1).strip() if m else ""), body
    except Exception:
        return "", ""


def segments(text):
    """把字符串拆成较细的片段（中文按 2 字以上连续段，英文数字按整词）。"""
    s = str(text or "")
    # 去掉括号内容和常见分隔
    s = re.sub(r"[（(][^）)]*[）)]", " ", s)
    parts = re.split(r"[\s/·,，、\-_+]+", s)
    out = []
    for p in parts:
        p = p.strip()
        if len(p) < 2:
            continue
        # 中英混合再切一次：「雷克沙ARES」→ 雷克沙 / ARES
        for m in re.finditer(r"[\u4e00-\u9fa5]{2,}|[A-Za-z0-9]{2,}", p):
            w = m.group(0)
            if w.lower() not in STOP and w not in STOP:
                out.append(w)
    return out


# 型号数字：RTX5060Ti / GX750A / FS140 / 990PRO ... 必须一致
# 🔴 2026-12-04：**只校验 4-5 位数字的型号**（RTX5060 / 12400 / 9070XT）。
#    3 位的（FS140 / TL-C12 / GX750A）容易和别的写法冲突
#    （「FS140」vs「Frost Spirit 140」），校验会误杀。
_MODEL = re.compile(r"[A-Za-z]{1,6}\s*\d{4,5}[A-Za-z]{0,3}")


def _models(text):
    """提取型号串，归一化（去空格、转小写）。"""
    out = set()
    src = str(text or "")
    for m in _MODEL.finditer(src):
        out.add(re.sub(r"\s+", "", m.group(0)).lower())
    return out


def match_score(name, title):
    """命中比例 + 型号一致性。

    🔴 2026-12-04：**光看词命中会误判。**
       实测：产品「技嘉RTX5060Ti」vs 标题「微星（MSI）魔龙 RTX 5070」
       命中 'RTX5060Ti'?? 不，命中率 50% —— 因为 'RTX' 和 'Ti' 都被当片段。
       但型号数字 5060 vs 5070 明显不同，不该判为对应。

       所以：型号数字必须一致，否则直接判不对应。
    """
    ks = segments(name)
    if not ks:
        return 0.0, []

    t = title.lower()
    hits = []
    for w in ks:
        wl = w.lower()
        if wl in t:
            hits.append(w)
            continue
        for tw in segments(title):
            if wl in tw.lower() or tw.lower() in wl:
                hits.append(w)
                break
    score = len(hits) / len(ks)

    # 型号校验：产品名里的型号数字，标题里必须有
    name_models = _models(name)
    if name_models:
        title_models = _models(title)
        title_all = re.sub(r"\s+", "", title).lower()
        ok_model = any(m in title_all or m in title_models
                       for m in name_models)
        if not ok_model:
            # 型号对不上 → 直接压到 0（不认这个链接）
            return 0.0, hits
    return score, hits


def main():
    d = json.load(io.open(P, encoding="utf-8"))
    KINDS = ("gpu", "cpu", "ram", "ssd", "psu", "motherboard", "case", "cooler")
    stat = {"verified": 0, "unverified": 0, "mismatch": 0, "not_jd": 0}
    mismatches = []

    for k in KINDS:
        items = (d.get(k) or {}).get("items") or []
        for x in items:
            bk = x.get("buyUrlKind")
            bu = x.get("buyUrl") or ""

            # 非 jd 的，如果之前被误改过，尝试用原 ZOL 页重新找 jd 链接
            if bk != "jd":
                stat["not_jd"] += 1
                continue

            m = re.search(r"item\.jd\.com/(\d+)\.html", bu)
            if not m:
                stat["not_jd"] += 1
                continue

            if x.get("jdStatus") == "verified":
                stat["verified"] += 1
                continue

            title, body = fetch_title(m.group(1))
            blocked = (not title) or any(w in title for w in BLOCK_WORDS)

            if blocked:
                x["jdStatus"] = "unverified"
                stat["unverified"] += 1
            else:
                score, hits = match_score(x.get("name"), title)
                if score >= 0.3:
                    x["jdStatus"] = "verified"
                    x["jdTitle"] = title[:80]
                    stat["verified"] += 1
                else:
                    x["buyUrl"] = x.get("url") or bu
                    x["buyUrlKind"] = "zol"
                    x.pop("jdStatus", None)
                    stat["mismatch"] += 1
                    mismatches.append(((x.get("name") or "")[:24],
                                       title[:34], round(score, 2)))
            time.sleep(0.3)
        print("  %-12s 完成" % k)

    io.open(P, "w", encoding="utf-8", newline="\n").write(
        json.dumps(d, ensure_ascii=False, indent=1))
    print()
    print("=" * 70)
    print(stat)
    if mismatches:
        print()
        print("真不对应（已改回 ZOL）：")
        for nm, t, r in mismatches[:8]:
            print("  %-24s %s (%.0f%%)" % (nm, t, r * 100))


if __name__ == "__main__":
    main()
