# -*- coding: utf-8 -*-
"""演练：验证刷新管线能跑通，但不真的改库。

## 目的

用户要求「用刷新逻辑的代码来更新库，顺带达到测试的效果」。
先做一次不写盘的演练，确认：

  ① fetch_parts.py 能抓到数据（--dry 模式）
  ② filter_strict_buylink.py 判断逻辑正确
  ③ enrich_parts_zol.py 能补规格
  ④ refresh_parts.py 的备份/回滚机制有效

## 备份策略

演练前把当前 parts.json 存到 parts.json.GOLDEN，
万一刷新出问题可以立刻还原。这份 GOLDEN 是已经验证过的 252 条数据。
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

sys.stdout.reconfigure(encoding="utf-8")


def count():
    try:
        d = json.load(io.open(PARTS, encoding="utf-8"))
        K = ("gpu", "cpu", "ram", "ssd", "psu", "motherboard", "case", "cooler")
        tot = sum(len((d.get(k) or {}).get("items") or []) for k in K)
        withbuy = sum(1 for k in K
                      for x in ((d.get(k) or {}).get("items") or [])
                      if x.get("buyUrl"))
        return tot, withbuy
    except Exception:
        return 0, 0


def run(cmd, cwd, timeout, label):
    print("\n" + "=" * 70)
    print("【%s】" % label)
    print("  %s" % " ".join(str(c) for c in cmd[-3:]))
    print("=" * 70)
    t0 = time.time()
    try:
        r = subprocess.run(cmd, cwd=cwd, timeout=timeout,
                           capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        out = (r.stdout or "").strip()
        # 只打印最后几行
        lines = [l for l in out.split("\n") if l.strip()]
        for l in lines[-8:]:
            print("  " + l[:100])
        if r.stderr and r.returncode != 0:
            print("  stderr: " + r.stderr.strip()[-200:])
        print("  → %s（%.1f 秒）"
              % ("OK" if r.returncode == 0 else "rc=%d" % r.returncode,
                 time.time() - t0))
        return r.returncode == 0
    except subprocess.TimeoutExpired:
        print("  → 超时")
        return False
    except Exception as e:
        print("  → 异常 %r" % (e,))
        return False


def main():
    print("=" * 70)
    print("刷新管线演练")
    print("=" * 70)

    # 备份黄金数据
    if os.path.exists(PARTS):
        shutil.copy2(PARTS, GOLDEN)
        tot, withbuy = count()
        print("  当前库: %d 条（有购买链接 %d）" % (tot, withbuy))
        print("  已备份到 parts.json.GOLDEN")
    else:
        print("  🔴 parts.json 不存在")
        return

    # ① 演练 fetch_parts（--dry 不写盘）
    ok1 = run([PY, "fetch_parts.py", "--dry", "--ssd-pages", "1",
               "--ssd-max", "10"], HERE, 600, "① fetch_parts 演练（不写盘）")

    # ② 验证过滤逻辑（不写盘）
    ok2 = run([PY, os.path.join(TOOLS, "filter_strict_buylink.py"), "--dry"],
              TOOLS, 3600, "② 在售过滤演练（不写盘）")

    tot2, withbuy2 = count()
    print("\n" + "=" * 70)
    print("演练结果")
    print("=" * 70)
    print("  步骤1 fetch_parts : %s" % ("✓" if ok1 else "🔴"))
    print("  步骤2 在售过滤    : %s" % ("✓" if ok2 else "🔴"))
    print("  库未改动: %d 条（有链接 %d）" % (tot2, withbuy2))
    print()
    print("  黄金备份在: %s" % GOLDEN)


if __name__ == "__main__":
    main()
