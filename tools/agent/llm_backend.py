# -*- coding: utf-8 -*-
"""llm_backend.py —— 模型后端适配层（Ollama ↔ 阿里云百炼）

## 为什么要这层

原来 `agent_pure._chat_tools` 直接调 Ollama 的 `/api/chat`，
格式是 Ollama 自己的：

    {"model": ..., "messages": [...], "tools": [...],
     "options": {"num_predict": 600, "temperature": 0, "num_ctx": 8192}}

百炼走 OpenAI 兼容协议，格式不同：

    POST https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions
    {"model": ..., "messages": [...], "tools": [...],
     "max_tokens": 600, "temperature": 0}

而且 tool_calls 的**结构也不同**：

    Ollama:   {"function": {"name": "x", "arguments": {...}}}      ← 参数是对象
    百炼:     {"id": "call_x", "type": "function",
               "function": {"name": "x", "arguments": "{\"a\":1}"}} ← 参数是 JSON 字符串

**所以适配层要做两件事**：
  ① 请求体格式转换
  ② 响应的 tool_calls 转回 Ollama 格式（让上层代码一行都不用改）

## 切换方式

```powershell
# 用百炼
$env:WB_BACKEND='bailian'
$env:BAILIAN_API_KEY='sk-xxx'
$env:MODEL='deepseek-v4.1-flash'

# 用本地 Ollama（默认，不设 WB_BACKEND 就是它）
$env:MODEL='route-v10-q8'
```

## 关键设计：失败自动回退

百炼超时/欠费/网络问题时，自动回退到本地 Ollama。
答辩现场不能因为这个卡住。

    WB_FALLBACK_TO_LOCAL=1（默认开）
"""
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

# ── 配置 ──────────────────────────────────────────────────────────
BACKEND = (os.environ.get("WB_BACKEND") or "ollama").strip().lower()

# 🔴 2026-12-03：**默认关闭 deepseek 的思考。**
#
#    实测（收尾轮，同输入）：
#      思考开启  3.1-3.7 秒，思考 341-378 token，其中一次回复 0 字
#      思考关闭  1.3-2.4 秒，思考 0，回复 369/174 字（更详细）
#
#    快 1.5-2.3 倍，且避免「思考吃光 max_tokens 导致正文为空」。
#    本项目的判断（调哪个工具、挑哪几台、怎么说）不需要长链推理。
#
#    要打开就设 WB_THINKING=1
THINKING = os.environ.get("WB_THINKING", "0").strip() in ("1", "true", "yes")

BAILIAN_KEY = (os.environ.get("BAILIAN_API_KEY")
               or os.environ.get("DASHSCOPE_API_KEY") or "").strip()
BAILIAN_URL = (os.environ.get("BAILIAN_BASE_URL")
               or "https://dashscope.aliyuncs.com/compatible-mode/v1"
               ).rstrip("/")
BAILIAN_MODEL = (os.environ.get("BAILIAN_MODEL")
                 or os.environ.get("MODEL") or "deepseek-v4.1-flash").strip()
BAILIAN_TIMEOUT = int(os.environ.get("BAILIAN_TIMEOUT", "120"))

OLLAMA = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434").rstrip("/")
# ⚠️ 本地模型名走**独立**变量。
#    因为 MODEL 可能被设成百炼的模型名（deepseek-v4.1-flash），
#    回退时用它去调 Ollama 会 404。
OLLAMA_MODEL = (os.environ.get("WB_LOCAL_MODEL")
                or os.environ.get("OLLAMA_MODEL")
                or "route-v10-q8").strip()
OLLAMA_TIMEOUT = int(os.environ.get("OLLAMA_TIMEOUT", "200"))

FALLBACK = os.environ.get("WB_FALLBACK_TO_LOCAL", "1") != "0"

# 记录上次用的后端，供 /api/health 报出来
_last_backend = {"name": BACKEND, "fallback": False, "err": ""}


def info():
    """给 /api/health 用的状态。"""
    return {
        "backend": _last_backend["name"],
        "fallback": _last_backend["fallback"],
        "fallback_err": _last_backend["err"],
        "bailian_configured": bool(BAILIAN_KEY),
        "bailian_model": BAILIAN_MODEL if BACKEND == "bailian" else None,
        "ollama_model": OLLAMA_MODEL,
    }


# ── 工具格式转换 ──────────────────────────────────────────────────

def _args_to_obj(args):
    """把 arguments 统一成 dict。

    百炼返回的是 JSON 字符串（'{"field":"brand"}'），
    Ollama 返回的是对象（{"field":"brand"}）。
    上层代码按对象用，所以这里统一。
    """
    if isinstance(args, dict):
        return args
    if isinstance(args, str):
        s = args.strip()
        if not s:
            return {}
        try:
            v = json.loads(s)
            return v if isinstance(v, dict) else {}
        except Exception:
            return {}
    return {}


def _msgs_to_openai(msgs):
    """把内部的 Ollama 消息格式投影成 OpenAI/百炼格式。

    🔴🔴 2026-12-03：**这是台式机路径不稳的真正根因。**

       内部一律用 Ollama 格式（tool_name / arguments 是对象），
       但百炼走 OpenAI 协议（tool_call_id / arguments 是 JSON 字符串）。
       之前 _call_bailian 把 msgs 原样发过去，导致：

         · tool 消息缺 tool_call_id → 服务端认不出这是哪次调用的结果
         · assistant.tool_calls 的 arguments 是 dict → 结构不合法

       症状：模型一轮轮调 list_parts，却始终"看不到"之前的查询结果，
       于是继续查，几轮后返回空（content='' tool_calls=[]）。

       修法：发请求前投影一次，内部代码完全不用动。
    """
    out = []
    for m in (msgs or []):
        role = m.get("role")
        if role == "tool":
            # Ollama: {"role":"tool","content":...,"tool_name":"x"}
            # OpenAI: {"role":"tool","content":...,"tool_call_id":"call_x"}
            out.append({
                "role": "tool",
                "content": m.get("content") or "",
                "tool_call_id": m.get("tool_call_id") or m.get("tool_name") or "call_0",
            })
            continue
        if role == "assistant" and m.get("tool_calls"):
            tcs = []
            for c in m["tool_calls"]:
                fn = c.get("function") or {}
                nm = fn.get("name") or ""
                if not nm:
                    continue
                args = fn.get("arguments")
                if not isinstance(args, str):
                    args = json.dumps(args or {}, ensure_ascii=False)
                tcs.append({
                    "id": c.get("id") or ("call_%d" % len(tcs)),
                    "type": "function",
                    "function": {"name": nm, "arguments": args},
                })
            out.append({
                "role": "assistant",
                "content": m.get("content") or "",
                "tool_calls": tcs,
            })
            continue
        # 其他消息：只留 role + content，丢掉 Ollama 专有字段
        out.append({"role": role, "content": m.get("content") or ""})
    return out


def _normalize_tool_calls(tcs):
    """把任意后端的 tool_calls 转成 Ollama 结构。

    Ollama 期望：
        [{"id": ..., "function": {"index": 0, "name": "stats",
                                  "arguments": {"field": "brand"}}}]
    """
    out = []
    for i, c in enumerate(tcs or []):
        fn = c.get("function") or {}
        name = fn.get("name") or ""
        if not name:
            continue
        out.append({
            "id": c.get("id") or ("call_%d_%d" % (int(time.time()), i)),
            "function": {
                "index": i,
                "name": name,
                "arguments": _args_to_obj(fn.get("arguments")),
            },
        })
    return out


# ── 两个后端 ──────────────────────────────────────────────────────

def _call_ollama(msgs, tools, npred, num_ctx):
    body = {"model": OLLAMA_MODEL, "messages": msgs, "stream": False,
            "think": False,
            "options": {"num_predict": npred,
                        "temperature": 0, "num_ctx": num_ctx}}
    if tools:
        body["tools"] = tools
    d = json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        OLLAMA + "/api/chat", data=d,
        headers={"Content-Type": "application/json; charset=utf-8"})
    with urllib.request.urlopen(req, timeout=OLLAMA_TIMEOUT) as r:
        o = json.loads(r.read().decode("utf-8"))
    msg = o.get("message") or {}
    return {
        "content": msg.get("content") or "",
        "tool_calls": _normalize_tool_calls(msg.get("tool_calls")),
        "_raw": msg,
    }


def _call_bailian(msgs, tools, npred):
    if not BAILIAN_KEY:
        raise RuntimeError("BAILIAN_API_KEY 没配置")

    body = {
        "model": BAILIAN_MODEL,
        # 🔴 投影成 OpenAI 格式（tool_call_id / arguments 字符串）
        "messages": _msgs_to_openai(msgs),
        "stream": False,
        "temperature": 0,
        "max_tokens": npred,
    }
    # 🔴 2026-12-03：关闭思考（详见文件顶部 THINKING 的说明）
    if not THINKING:
        body["enable_thinking"] = False
    if tools:
        # 百炼要标准 OpenAI 工具结构，我们的 TOOLS 已经是了
        body["tools"] = tools
        body["tool_choice"] = "auto"

    d = json.dumps(body, ensure_ascii=False).encode("utf-8")

    # 🔴 2026-12-05：**429 自动重试。**
    #    全量测试（3299 条连发）时实测出现 15 次 HTTP 429 Too Many Requests，
    #    原来没有重试直接失败。答辩时多评委同时试也可能触发。
    #    429（限流）和 5xx（服务端临时故障）都重试，指数退避。
    _o = None
    _last_err = None
    for _attempt in range(4):          # 1 次原始 + 3 次重试
        req = urllib.request.Request(
            BAILIAN_URL + "/chat/completions", data=d,
            headers={"Content-Type": "application/json; charset=utf-8",
                     "Authorization": "Bearer " + BAILIAN_KEY})
        try:
            with urllib.request.urlopen(req, timeout=BAILIAN_TIMEOUT) as r:
                _o = json.loads(r.read().decode("utf-8"))
            break
        except urllib.error.HTTPError as e:
            _last_err = e
            # 只重试限流和服务端错误；401/400 这类重试也没用
            if e.code not in (429, 500, 502, 503, 504) or _attempt >= 3:
                raise
            _wait = 1.5 * (2 ** _attempt)
            try:
                print("[llm_backend] HTTP %d，%.1f 秒后重试（第 %d 次）"
                      % (e.code, _wait, _attempt + 1), flush=True)
            except Exception:
                pass
            time.sleep(_wait)
        except Exception as e:
            _last_err = e
            if _attempt >= 3:
                raise
            time.sleep(1.5 * (2 ** _attempt))

    if _o is None:
        raise _last_err or RuntimeError("百炼调用失败")

    o = _o

    ch = (o.get("choices") or [{}])[0]
    msg = ch.get("message") or {}
    return {
        "content": msg.get("content") or "",
        "tool_calls": _normalize_tool_calls(msg.get("tool_calls")),
        "finish_reason": ch.get("finish_reason"),
        "usage": o.get("usage"),
    }


# ── 对外唯一入口 ──────────────────────────────────────────────────

def chat(msgs, tools=None, npred=600, num_ctx=8192):
    """统一入口。返回 {"content": str, "tool_calls": [...]}。

    ⚠️ 返回格式**永远**是 Ollama 结构（tool_calls 里 arguments 是对象），
       所以 agent_pure 的调用方一行都不用改。
    """
    global _last_backend

    if BACKEND != "bailian":
        _last_backend = {"name": "ollama", "fallback": False, "err": ""}
        return _call_ollama(msgs, tools, npred, num_ctx)

    # ── 百炼优先 ──
    try:
        out = _call_bailian(msgs, tools, npred)
        _last_backend = {"name": "bailian", "fallback": False, "err": ""}
        return out
    except Exception as e:                                   # noqa: BLE001
        err = "%s: %s" % (type(e).__name__, str(e)[:180])
        print("[llm_backend] 百炼失败 → %s" % err, flush=True)
        if not FALLBACK:
            raise
        # 回退本地
        try:
            out = _call_ollama(msgs, tools, npred, num_ctx)
            _last_backend = {"name": "ollama", "fallback": True, "err": err}
            print("[llm_backend] 已回退本地 %s" % OLLAMA_MODEL, flush=True)
            return out
        except Exception as e2:                              # noqa: BLE001
            _last_backend = {"name": "none", "fallback": True,
                             "err": err + " | 本地也失败: %s" % str(e2)[:80]}
            raise


def selftest():
    """连通性自检，给命令行用。"""
    print("=" * 68)
    print("模型后端自检")
    print("=" * 68)
    print("  WB_BACKEND      : %s" % BACKEND)
    print("  百炼 key        : %s" % ("已配置（%s...）" % BAILIAN_KEY[:8]
                                      if BAILIAN_KEY else "🔴 未配置"))
    print("  百炼模型        : %s" % BAILIAN_MODEL)
    print("  百炼端点        : %s" % BAILIAN_URL)
    print("  本地模型        : %s" % OLLAMA_MODEL)
    print("  失败回退本地    : %s" % ("开" if FALLBACK else "关"))
    print()

    ok = True
    if BACKEND == "bailian":
        print("▶ 测百炼…")
        t0 = time.time()
        try:
            r = _call_bailian(
                [{"role": "user", "content": "说“通了”两个字"}], None, 20)
            print("  ✓ %.2f 秒，回答：%s"
                  % (time.time() - t0, (r.get("content") or "")[:40]))
        except Exception as e:
            print("  🔴 %s: %s" % (type(e).__name__, str(e)[:200]))
            ok = False

        print("▶ 测百炼的工具调用…")
        try:
            import pure_tools as T
            r = _call_bailian(
                [{"role": "system",
                  "content": "涉及数字必须先调工具。"},
                 {"role": "user", "content": "库里有哪些品牌"}],
                T.TOOLS, 200)
            names = [c["function"]["name"] for c in r["tool_calls"]]
            print("  %s tool_calls=%s"
                  % ("✓" if names else "🔴 没调工具", names))
            if not names:
                ok = False
        except Exception as e:
            print("  🔴 %s: %s" % (type(e).__name__, str(e)[:200]))
            ok = False

    print("▶ 测本地 Ollama…")
    try:
        r = _call_ollama([{"role": "user", "content": "hi"}], None, 5, 2048)
        print("  ✓ %s 可用" % OLLAMA_MODEL)
    except Exception as e:
        print("  %s %s" % ("⚠" if BACKEND == "bailian" else "🔴",
                           str(e)[:120]))

    print()
    print("结论：%s" % ("✅ 可用" if ok else "🔴 有问题"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(selftest())
