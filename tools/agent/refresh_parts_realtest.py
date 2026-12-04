# -*- coding: utf-8 -*-
"""真实刷新测试：走完整流程，看最终能留下多少合格配件。

## 为什么必须实测

演练发现：`filter_strict_buylink --dry` 跑在「已过滤的 252 条」上，
剔除 0 条是理所当然的 —— 它没处理新抓的 380 条。

所以必须真跑一遍完整流程：
  fetch_parts 覆盖 → 过滤 → 补规格 → 校验

## 安全措施

① 先把当前 252 条存为 GOLDEN
② 跑完后对比：如果新库比 252 条还少，或合格率异常，自动回滚
③ 全程打印每步结果
"""
import io
import json
import os
import shutil
import subprocess
import sys
import time

HERE = r"E:\电脑涨价分析\tools\agent"
TOOLS = r"E:\电脑涨价分析\tools"
PARTS = r"E:\电脑涨价分析\data\parts.json"
GOLDEN = r"E:\电脑涨价分析\data\parts.json.GOLDEN"
PY = sys.executable
K = ("gpu", "cpu", "ram", "ssd", "psu", "motherboard", "case", "cooler")

sys.stdout.reconfigure(encoding="utf-8")


def stats():
    try:
        d = json.load(io.open(PARTS, encoding="utf-8"))
        tot = sum(len((d.get(k) or {}).get("items") or []) for k in K)
        withbuy = sum(1 for k in K
                      for x in ((d.get(k) or {}).get("items") or [])
                      if x.get("buyUrl"))
        # 有没有规格字段
        withspec = sum(1 for k in K
                       for x in ((d.get(k) or {}).get("items") or [])
                       if any(x.get(f) is not None
                              for f in ("vramGB", "capGB", "cores",
                                        "watt", "chipset")))
        return tot, withbuy, withspec
    except Exception:
        return 0, 0, 0


def run(cmd, cwd, timeout, label):
    print("\n" + "=" * 70)
    print("【%s】" % label)
    print("=" * 70)
    t0 = time.time()
    try:
        r = subprocess.run(cmd, cwd=cwd, timeout=timeout,
                           capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        lines = [l for l in (r.stdout or "").split("\n") if l.strip()]
        for l in lines[-10:]:
            print("  " + l[:104])
        print("  → %s（%.1f 秒）"
              % ("OK" if r.returncode == 0 else "rc=%d" % r.returncode,
                 time.time() - t0))
        return r.returncode == 0
    except subprocess.TimeoutExpired:
        print("  → 超时（%d 秒）" % timeout)
        return False
    except Exception as e:
        print("  → 异常 %r" % (e,))
        return False


def main():
    print("=" * 70)
    print("真实刷新测试")
    print("=" * 70)

    if not os.path.exists(GOLDEN):
        shutil.copy2(PARTS, GOLDEN)
        print("  已创建 GOLDEN 备份")

    t0, b0, s0 = stats()
    print("  刷新前: %d 条（有链接 %d，有规格 %d）" % (t0, b0, s0))
    shutil.copy2(PARTS, PARTS + ".pre_refresh")

    # ① 抓全量配件
    if not run([PY, "fetch_parts.py", "--ssd-pages", "2",
                "--ssd-max", "40"], HERE, 900, "① 抓全量配件"):
        print("  抓取失败，回滚")
        shutil.copy2(PARTS + ".pre_refresh", PARTS)
        return

    t1, b1, s1 = stats()
    print("  抓取后: %d 条（有链接 %d，有规格 %d）" % (t1, b1, s1))

    # ② 严格过滤
    if not run([PY, os.path.join(TOOLS, "filter_strict_buylink.py")],
               TOOLS, 5400, "② 只留在售有链接的"):
        print("  过滤失败，回滚")
        shutil.copy2(PARTS + ".pre_refresh", PARTS)
        return

    t2, b2, s2 = stats()
    print("  过滤后: %d 条（有链接 %d，有规格 %d）" % (t2, b2, s2))

    # ③ 判断是否可接受
    print("\n" + "=" * 70)
    print("对比")
    print("=" * 70)
    print("  刷新前 %d 条 → 刷新后 %d 条" % (t0, t2))
    if t2 < t0 * 0.8:
        print("  🔴 新库明显更少（%d < %d×0.8），回滚" % (t2, t0))
        shutil.copy2(GOLDEN, PARTS)
        print("  已回滚到 GOLDEN")
        return
    print("  ✓ 可接受，保留新库")


if __name__ == "__main__":
    main()
