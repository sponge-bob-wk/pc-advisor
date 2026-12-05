# -*- coding: utf-8 -*-
"""用 566 条真实用户问法做端到端测试。

## 判定标准（答辩视角）

一个问题算「通过」必须满足：
  ① 不报错、不空白
  ② 回答长度 ≥ 8 字
  ③ 不含异常词（调用失败/Traceback/None/null/undefined）
  ④ 响应 ≤ 40 秒

## 输出

· 逐条结果存 JSON（便于复查）
· 只打印失败项 + 汇总
"""
import json
import os
import sys
import time
import urllib.request
from collections import Counter

sys.stdout.reconfigure(encoding="utf-8")

B = "http://127.0.0.1:7860/api/chat"
_SRC = os.environ.get(
    "WB_QUESTIONS", r"E:\电脑涨价分析\data\real_questions.json")
QS = json.load(open(_SRC, encoding="utf-8"))

BAD_WORDS = ("调用失败", "模型失败", "Traceback", "None", "null",
             "undefined", "系统错误", "内部错误")

_SEEN = {}


def ask(q, uid):
    payload = {"text": q}
    if _SEEN.get(uid):
        payload["seen"] = _SEEN[uid]
    body = json.dumps(payload).encode()
    req = urllib.request.Request(B + "?u=" + uid, data=body,
                                 headers={"Content-Type": "application/json"})
    t0 = time.time()
    try:
        d = json.loads(urllib.request.urlopen(req, timeout=120).read())
        if d.get("seen"):
            _SEEN[uid] = d["seen"]
        return d, time.time() - t0, None
    except Exception as e:
        return None, time.time() - t0, str(e)[:50]


def main(limit=None, batch_name="all"):
    qs = QS[:limit] if limit else QS
    print("测试 %d 条真实问法" % len(qs))
    print("=" * 90)

    results = []
    fails = []
    t_start = time.time()

    for i, item in enumerate(qs, 1):
        q = item["q"]
        src = item["src"]
        # 每条用独立 uid（模拟新用户），避免上下文干扰
        d, sec, err = ask(q, "rq%d" % i)

        ok = True
        why = ""

        if err:
            ok, why = False, "请求失败: " + err
        else:
            rep = str(d.get("reply") or "")
            if not rep.strip():
                ok, why = False, "回答空白"
            elif len(rep) < 8:
                ok, why = False, "回答过短(%d字): %s" % (len(rep), rep[:20])
            else:
                for w in BAD_WORDS:
                    if w in rep:
                        ok, why = False, "含异常词「%s」" % w
                        break
            if ok and sec > 40:
                ok, why = False, "响应 %.0f 秒过慢" % sec

        results.append({"q": q, "src": src, "ok": ok, "why": why,
                        "sec": round(sec, 1),
                        "reply": str((d or {}).get("reply") or "")[:300],
                        "cards": len((d or {}).get("cards") or []),
                        "pcs": len((d or {}).get("pcBuilds") or [])})
        if not ok:
            fails.append(results[-1])
            print("  🔴 [%d/%d] %s" % (i, len(qs), q[:40]))
            print("       %s" % why[:80])

        if i % 50 == 0:
            el = time.time() - t_start
            print("  ... %d/%d 完成，已用 %.0f 秒，失败 %d"
                  % (i, len(qs), el, len(fails)), flush=True)

    el = time.time() - t_start
    print()
    print("=" * 90)
    print("汇总")
    print("=" * 90)
    ok_n = sum(1 for r in results if r["ok"])
    print("  通过 %d / %d = %.1f%%" % (ok_n, len(results),
                                       100 * ok_n / len(results)))
    print("  总耗时 %.0f 秒，平均 %.1f 秒/条"
          % (el, el / len(results)))
    secs = [r["sec"] for r in results]
    print("  响应时间：最快 %.1f，最慢 %.1f，中位 %.1f"
          % (min(secs), max(secs), sorted(secs)[len(secs) // 2]))

    if fails:
        print()
        print("  失败分类：")
        c = Counter()
        for f in fails:
            if "请求失败" in f["why"]:
                c["请求失败"] += 1
            elif "空白" in f["why"]:
                c["回答空白"] += 1
            elif "过短" in f["why"]:
                c["回答过短"] += 1
            elif "异常词" in f["why"]:
                c["含异常词"] += 1
            elif "过慢" in f["why"]:
                c["响应过慢"] += 1
            else:
                c["其他"] += 1
        for k, v in c.most_common():
            print("    %-12s %d" % (k, v))

    out = r"E:\电脑涨价分析\data\realtest_%s.json" % batch_name
    json.dump(results, open(out, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print()
    print("  明细已存 %s" % out)


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else None
    name = sys.argv[2] if len(sys.argv) > 2 else "all"
    main(n, name)
