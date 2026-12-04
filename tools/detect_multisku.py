# -*- coding: utf-8 -*-
"""识别并处理「多 SKU 汇总链接」。

## 用户反馈

「Intel 酷睿i3 9100F ¥600 估算，点开99元」

核实京东页标题：

    英特尔(Intel）67 89代 酷睿 i3 i5 i7 i9 全系列处理器
    拆机CPU 店保一年 cpu i3 9100F散片

这是一个商品页卖**全系列 CPU**，价格 ¥99 是最低 SKU（比如老赛扬），
不是 i3-9100F 的价。

## 问题影响

用户点开看到的价格和库里差 6 倍，直接摧毁可信度。

## 判据

京东标题里出现「全系列」「系列处理器」「多款可选」「任选」等词，
或者标题里出现 ≥3 个不同型号的 → 判定为多 SKU 页。

## 处理

这类链接不可信（不知道该 SKU 的价）：
  · buyUrl 保留（用户还能去看）
  · 但标记 buyUrlMultiSku=True
  · 前端应显示「该链接含多个型号，价格以实际选择为准」

同时提醒：这类配件的价格应该以 ZOL 参考价为准，不用电商价。

## 顺带说明「散片」

散片 = 只有芯片，无包装无原装散热器，通常无官方质保（店保）
盒装 = 带包装 + 原装散热器 + 官方质保

两者同名同型号，价格差 10-20%。库里没区分，这也是个问题。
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

MULTI_WORDS = ("全系列", "系列处理器", "多款可选", "任选", "多个型号",
               "各型号", "全系", "多种规格")


def jd_title(url, tries=3):
    for _ in range(tries):
        try:
            req = urllib.request.Request(
                url, headers={"User-Agent": UA,
                              "Referer": "https://m.jd.com/"})
            with urllib.request.urlopen(req, timeout=12) as r:
                body = r.read(120000).decode("utf-8", errors="ignore")
            m = re.search(r"<title>([^<]{2,160})</title>", body)
            t = m.group(1).strip() if m else ""
            if t and "京东验证" not in t:
                return t
        except Exception:
            pass
        time.sleep(4)
    return ""


def is_multi_sku(title):
    if not title:
        return False, ""
    for w in MULTI_WORDS:
        if w in title:
            return True, w
    # 标题里出现 3 个以上不同型号数字
    models = set(re.findall(r"\b[iI]\s?[3579]\s?-?\s?\d{4,5}", title))
    if len(models) >= 3:
        return True, "%d 个型号" % len(models)
    return False, ""


def main():
    d = json.load(io.open(P, encoding="utf-8"))
    KINDS = ("gpu", "cpu", "ram", "ssd", "psu", "motherboard", "case", "cooler")

    checked = 0
    multi = []
    for k in KINDS:
        for x in (d.get(k) or {}).get("items") or []:
            if x.get("buyUrlKind") != "jd":
                continue
            checked += 1
            title = jd_title(x.get("buyUrl"))
            if not title:
                continue
            flag, why = is_multi_sku(title)
            if flag:
                x["buyUrlMultiSku"] = True
                x["buyUrlNote"] = "该链接含多个型号（%s），价格以实际选择为准" % why
                multi.append((k, x.get("name"), x.get("price"), why, title))
            time.sleep(0.4)

    io.open(P, "w", encoding="utf-8", newline="\n").write(
        json.dumps(d, ensure_ascii=False, indent=1))

    print("检查京东链接 %d 条" % checked)
    print("多 SKU 汇总页 %d 条：" % len(multi))
    for k, nm, p, why, t in multi:
        print("\n  [%s] %-32s ¥%s" % (k, (nm or "")[:30], p))
        print("      触发: %s" % why)
        print("      标题: %s" % t[:70])


if __name__ == "__main__":
    main()
