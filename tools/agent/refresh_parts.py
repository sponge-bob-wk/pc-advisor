# -*- coding: utf-8 -*-
"""把「配件刷新」重做成带完整数据管线的版本。

## 问题

刷新链路里的 `parts` 步骤直接跑 `fetch_parts.py`，而它：
  · 只写 name / price / url / pid
  · **不写** vramGB / capGB / watt / chipset（规格）
  · **不写** buyUrl / buyUrlKind（购买链接）
  · **不写** onSale（在售状态）

也就是说：**用户一点刷新按钮，昨晚做的所有数据优化全丢**，
配件库退回只有名字和价格的状态，而且会把「没有电商链接」的
劣质配件重新抓回来。

## 改法

把 `parts` 步骤换成新的 `refresh_parts.py`，一条完整的管线：

    ① fetch_parts.py        抓列表页 → 基础数据（name/price/url）
    ② filter_strict_buylink 只留报价区内有京东/淘宝链接的
    ③ enrich_parts_zol      从详情页抓真实规格（显存/容量/瓦数/芯片组）
    ④ 单位校验               2TB → 2048，防止容量单位错

⚠️ 每一步失败都不能让整条链路崩 —— 配件是辅助数据，
   刷不动就保留旧数据，不能把机型价格刷新也拖垮。

## 兼容

`refresh_engine.py` 的 `parts` 步骤改成调用这个脚本，
其余步骤（prices / bench / notes …）不动。
"""
import io
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)                  # E:\电脑涨价分析\tools
DATA = os.path.join(os.path.dirname(TOOLS), "data")
PARTS = os.path.join(DATA, "parts.json")
PY = sys.executable


def run(cmd, cwd, timeout, label):
    """跑一个子脚本，失败不抛（配件是辅助数据）。"""
    print("[refresh_parts] %s ..." % label, flush=True)
    t0 = time.time()
    try:
        r = subprocess.run(cmd, cwd=cwd, timeout=timeout,
                           capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        ok = r.returncode == 0
        print("[refresh_parts] %s %s（%.1f 秒）"
              % (label, "完成" if ok else "失败 rc=%d" % r.returncode,
                 time.time() - t0), flush=True)
        if not ok and r.stderr:
            print("[refresh_parts]   stderr: %s"
                  % r.stderr.strip()[-300:], flush=True)
        return ok
    except subprocess.TimeoutExpired:
        print("[refresh_parts] %s 超时（%d 秒）" % (label, timeout), flush=True)
        return False
    except Exception as e:
        print("[refresh_parts] %s 异常：%r" % (label, e), flush=True)
        return False


def backup():
    if os.path.exists(PARTS):
        bak = PARTS + ".refreshbak"
        try:
            with open(PARTS, "rb") as f:
                data = f.read()
            with open(bak, "wb") as f:
                f.write(data)
            print("[refresh_parts] 已备份 parts.json（%d 字节）" % len(data),
                  flush=True)
            return True
        except Exception as e:
            print("[refresh_parts] 备份失败：%r" % e, flush=True)
    return False


def restore():
    bak = PARTS + ".refreshbak"
    if os.path.exists(bak):
        try:
            with open(bak, "rb") as f:
                data = f.read()
            with open(PARTS, "wb") as f:
                f.write(data)
            print("[refresh_parts] 已回滚到备份", flush=True)
            return True
        except Exception as e:
            print("[refresh_parts] 回滚失败：%r" % e, flush=True)
    return False


def count_items():
    try:
        with open(PARTS, encoding="utf-8") as f:
            d = json.load(f)
        return sum(len((d.get(k) or {}).get("items") or [])
                   for k in ("gpu", "cpu", "ram", "ssd", "psu",
                             "motherboard", "case", "cooler"))
    except Exception:
        return 0


def main():
    print("=" * 60, flush=True)
    print("[refresh_parts] 配件刷新开始", flush=True)
    print("=" * 60, flush=True)

    before = count_items()
    backup()

    # ① 抓基础数据
    ok1 = run([PY, "fetch_parts.py", "--ssd-pages", "3", "--ssd-max", "60"],
              HERE, 600, "① 抓配件列表")
    if not ok1:
        print("[refresh_parts] 抓取失败 → 保留旧数据", flush=True)
        restore()
        return {"ok": False, "stage": "fetch", "items": before}

    # ② 严格过滤（只留报价区内有电商购买链接的）
    ok2 = run([PY, os.path.join(TOOLS, "filter_strict_buylink.py")],
              TOOLS, 3600, "② 只留在售有链接的")
    if not ok2:
        print("[refresh_parts] 过滤失败 → 保留旧数据", flush=True)
        restore()
        return {"ok": False, "stage": "filter", "items": before}

    mid = count_items()
    if mid < 30:
        print("[refresh_parts] 🔴 过滤后只剩 %d 条，太少 → 回滚" % mid,
              flush=True)
        restore()
        return {"ok": False, "stage": "too_few", "items": before}

    # ③ 补规格字段
    ok3 = run([PY, os.path.join(TOOLS, "enrich_parts_zol.py"), "9999"],
              TOOLS, 3600, "③ 补真实规格")
    if not ok3:
        print("[refresh_parts] 补规格失败（不致命，继续）", flush=True)

    # ④ 单位校验 + 修异常
    ok4 = run([PY, os.path.join(TOOLS, "final_fix_fields.py")],
              TOOLS, 1200, "④ 校验容量单位")
    if not ok4:
        print("[refresh_parts] 单位校验失败（不致命，继续）", flush=True)

    after = count_items()
    print("=" * 60, flush=True)
    print("[refresh_parts] 完成：%d → %d 条" % (before, after), flush=True)
    print("=" * 60, flush=True)
    return {"ok": True, "before": before, "after": after}


if __name__ == "__main__":
    r = main()
    print(json.dumps(r, ensure_ascii=False))
