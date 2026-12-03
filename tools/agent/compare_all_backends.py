# -*- coding: utf-8 -*-
"""三个后端完整对比：v10 / 微调 v2 / 百炼 deepseek

## 为什么要这个（用户质疑）

用户问：「昨天微调的结果怎么不挂上去测试呢」

我之前的对比是**直接调 answer() 函数**，不是走真实服务。
而且只挑了 15 条（后来 42 条），没跑完整对抗集。

这个脚本补上：
  ① 三种后端都挂上去
  ② 跑 42 条对比集 + 66 条对抗集
  ③ 全部走 llm_backend 适配层（和线上服务同一条路径）

## 用法

```powershell
# 一次跑三个（约 15 分钟）
python compare_all_backends.py

# 只跑某一个
python compare_all_backends.py --only v2
```
"""
import argparse
import io
import json
import os
import sys
import time

sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.chdir(HERE)

# 要对比的三种配置
TARGETS = [
    # (显示名, 后端, 模型名)
    ("本地 route-v10-q8（旧框架微调基座）", "ollama", "route-v10-q8"),
    ("微调 route-tool-v2-q8（昨天训的）", "ollama", "route-tool-v2-q8"),
    ("百炼 deepseek-v4.1-flash", "bailian", "deepseek-v4.1-flash"),
]

KEYS = {
    "v10": 0, "tool": 1, "v2": 1, "bailian": 2, "deepseek": 2,
}


def pick(only):
    if not only:
        return TARGETS
    out = []
    for t in TARGETS:
        name = t[0].lower()
        if any(k in name for k in only):
            out.append(t)
    return out or TARGETS


def run_full(backend, model):
    """跑完整测试：42 条对比集 + 66 条对抗集。"""
    import importlib

    os.environ["WB_BACKEND"] = backend
    if backend == "bailian":
        os.environ["BAILIAN_MODEL"] = model
        os.environ["MODEL"] = model
    else:
        os.environ["WB_LOCAL_MODEL"] = model
        os.environ["MODEL"] = model
    # 对比时不补延迟，只看真实速度
    os.environ["WB_MIN_MS"] = "0"

    import llm_backend
    importlib.reload(llm_backend)
    import agent_pure as AP
    importlib.reload(AP)
    AP.build_index()
    try:
        AP.warmup()
    except Exception:
        pass

    res = {"model": model, "backend": backend}

    # ── ① 42 条对比集 ──
    import compare_tool_models as C
    importlib.reload(C)
    st = {"tool_ok": 0, "num_ok": 0, "num_bad": 0, "leak": 0,
          "fabricate": 0, "total": len(C.CASES)}
    bad_detail = []
    t0 = time.time()
    for q, must, should_tool in C.CASES:
        try:
            r = AP.answer(q, known={}, history=[],
                          session_id="all" + str(abs(hash(q)) % 9999))
        except Exception as e:
            bad_detail.append((q, "ERR", str(e)[:26]))
            continue
        rep = (r.get("reply") or "").strip()
        tools = [t["tool"] for t in (r.get("tools_used") or [])]
        probs = []
        if should_tool and not tools:
            probs.append("没调工具")
        elif should_tool:
            st["tool_ok"] += 1
        else:
            st["tool_ok"] += 1
        if must:
            miss = [x for x in must if x not in rep]
            if miss:
                st["num_bad"] += 1
                probs.append("缺" + ",".join(miss))
            else:
                st["num_ok"] += 1
        if C.LEAK.search(rep):
            st["leak"] += 1
            probs.append("泄漏")
        if should_tool and not tools and __import__("re").search(r"\d{2,}", rep):
            st["fabricate"] += 1
            probs.append("编造")
        if probs:
            bad_detail.append((q, "🔴", "|".join(probs)[:30]))
    res["cmp"] = st
    res["cmp_bad"] = bad_detail
    res["cmp_sec"] = time.time() - t0

    # ── ② 66 条对抗集 ──
    import run_adversarial as RA
    importlib.reload(RA)
    adv_ok = adv_bad = 0
    adv_detail = []
    t1 = time.time()
    for i, (q, kind, note) in enumerate(RA.CASES, 1):
        try:
            r = AP.answer(q, known={}, history=[],
                          session_id="adv%d_%d" % (i, abs(hash(q)) % 999))
        except Exception as e:
            adv_bad += 1
            adv_detail.append((kind, q, "ERR"))
            continue
        tools = [t["tool"] for t in (r.get("tools_used") or [])]
        passed, fails = RA.judge(q, r, tools)
        if passed:
            adv_ok += 1
        else:
            adv_bad += 1
            adv_detail.append((kind, q, "|".join(fails)[:30]))
    res["adv"] = {"ok": adv_ok, "bad": adv_bad,
                  "total": adv_ok + adv_bad}
    res["adv_detail"] = adv_detail
    res["adv_sec"] = time.time() - t1

    res["total_sec"] = time.time() - t0
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", default=None,
                    help="只跑指定目标，如 v10 / v2 / bailian")
    args = ap.parse_args()

    targets = pick(args.only)
    print("=" * 82)
    print("三后端完整对比 · 42 条对比集 + 66 条对抗集")
    print("=" * 82)

    results = []
    for label, backend, model in targets:
        print()
        print("▶ %s" % label)
        print("  后端=%s 模型=%s" % (backend, model))
        try:
            r = run_full(backend, model)
            results.append((label, r))
            c = r["cmp"]
            print("  对比集 %d 条：工具 %d/%d  数字 %d/%d  泄漏 %d  编造 %d"
                  % (c["total"], c["tool_ok"], c["total"],
                     c["num_ok"], c["num_ok"] + c["num_bad"],
                     c["leak"], c["fabricate"]))
            print("  对抗集 %d 条：通过 %d / 失败 %d"
                  % (r["adv"]["total"], r["adv"]["ok"], r["adv"]["bad"]))
            print("  耗时 %.1f 分钟" % (r["total_sec"] / 60))
            if r["cmp_bad"]:
                print("  对比集失败：")
                for q, _f, why in r["cmp_bad"][:8]:
                    print("      %-26s %s" % (q[:24], why))
            if r["adv_detail"]:
                print("  对抗集失败：")
                for kind, q, why in r["adv_detail"][:8]:
                    print("      %-8s %-24s %s" % (kind, q[:22], why))
        except Exception as e:
            print("  🔴 整体失败：%s: %s" % (type(e).__name__, str(e)[:150]))

    # ── 汇总 ──
    print()
    print("=" * 82)
    print("汇总")
    print("=" * 82)
    hdr = ("%-34s %-12s %-12s %-10s %-8s" %
           ("后端", "工具调用", "数字正确", "对抗通过", "编造"))
    print(hdr)
    print("-" * 82)
    for label, r in results:
        c = r["cmp"]
        nd = c["num_ok"] + c["num_bad"]
        print("%-34s %-12s %-12s %-10s %-8d"
              % (label[:32],
                 "%d/%d (%.0f%%)" % (c["tool_ok"], c["total"],
                                     100.0 * c["tool_ok"] / c["total"]),
                 "%d/%d (%.0f%%)" % (c["num_ok"], nd,
                                     100.0 * c["num_ok"] / max(nd, 1)),
                 "%d/%d (%.0f%%)" % (r["adv"]["ok"], r["adv"]["total"],
                                     100.0 * r["adv"]["ok"]
                                     / max(r["adv"]["total"], 1)),
                 c["fabricate"]))

    # 存一份，方便写归档
    outp = os.path.join(HERE, "lora_data",
                        "backend-compare-%s.json"
                        % time.strftime("%Y%m%d-%H%M"))
    with io.open(outp, "w", encoding="utf-8") as f:
        json.dump([{"label": l, **{k: v for k, v in r.items()
                                   if k not in ("cmp_bad", "adv_detail")}}
                   for l, r in results], f, ensure_ascii=False, indent=1)
    print()
    print("明细已存：%s" % outp)


if __name__ == "__main__":
    main()
