"""第一次对话：调用 DeepSeek API，打印返回结果的全部字段，并计算 token 费用。

输入单价：0.8 元 / 百万 tokens
输出单价：2.7 元 / 百万 tokens
"""

import json
import os
import sys
from decimal import Decimal

from langchain_openai import ChatOpenAI

BASE_URL = "https://api.deepseek.com"
MODEL = os.environ.get("DEEPSEEK_MODEL", "deepseek-flash")
PRICE_IN = Decimal("0.8") / Decimal(1_000_000)   # 元 / token
PRICE_OUT = Decimal("2.7") / Decimal(1_000_000)  # 元 / token

api_key = os.environ.get("DEEPSEEK_API_KEY") or os.environ.get("API_KEY")
if not api_key:
    sys.exit("未找到 DEEPSEEK_API_KEY / API_KEY 环境变量")

ok = api_key[:10] + "*" * 8
print("=" * 72)
print(f"API Key      : {ok}  (len={len(api_key)}, 来自环境变量 DEEPSEEK_API_KEY)")
print(f"Base URL     : {BASE_URL}")
print(f"模型         : {MODEL}")
print("=" * 72)

llm = ChatOpenAI(
    model=MODEL,
    base_url=BASE_URL,
    api_key=api_key,
    temperature=0,
    max_tokens=256,
)

question = "你好，请用一句话介绍你自己，并说明你是谁训练的。"
print(f"\n>>> 用户提问: {question}\n")

resp = llm.invoke(question)

print("-" * 72)
print("一、返回结果各字段（逐一输出）")
print("-" * 72)
fields = [
    ("type", getattr(resp, "type", None)),
    ("name", getattr(resp, "name", None)),
    ("id", getattr(resp, "id", None)),
    ("content", getattr(resp, "content", None)),
    ("additional_kwargs", getattr(resp, "additional_kwargs", None)),
    ("response_metadata", getattr(resp, "response_metadata", None)),
    ("usage_metadata", getattr(resp, "usage_metadata", None)),
    ("tool_calls", getattr(resp, "tool_calls", None)),
    ("invalid_tool_calls", getattr(resp, "invalid_tool_calls", None)),
    ("tool_call_chunks", getattr(resp, "tool_call_chunks", None)),
]
for name, value in fields:
    if isinstance(value, (dict, list)):
        shown = json.dumps(value, ensure_ascii=False, indent=2, default=str)
    else:
        shown = repr(value)
    print(f"\n[{name}]\n{shown}")

print("\n" + "-" * 72)
print("二、response_metadata 内部展开")
print("-" * 72)
for k, v in (resp.response_metadata or {}).items():
    print(f"  {k:22s} = {json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v}")

usage = (resp.response_metadata or {}).get("token_usage", {}) or {}
print("\n" + "-" * 72)
print("三、token 用量")
print("-" * 72)
print(f"  prompt_tokens        (输入) = {usage.get('prompt_tokens')}")
print(f"  completion_tokens    (输出) = {usage.get('completion_tokens')}")
print(f"  total_tokens         (合计) = {usage.get('total_tokens')}")
for k in ("prompt_cache_hit_tokens", "prompt_cache_miss_tokens",
          "completion_tokens_details", "prompt_tokens_details"):
    if k in usage:
        print(f"  {k:22s} = {json.dumps(usage[k], ensure_ascii=False) if isinstance(usage[k], (dict, list)) else usage[k]}")

tin = int(usage.get("prompt_tokens") or 0)
tout = int(usage.get("completion_tokens") or 0)
cost_in = Decimal(tin) * PRICE_IN
cost_out = Decimal(tout) * PRICE_OUT
total = cost_in + cost_out

print("\n" + "-" * 72)
print("四、费用计算")
print("-" * 72)
print(f"  输入: {tin:>6} tokens × 0.8 元/百万 = {cost_in:.8f} 元")
print(f"  输出: {tout:>6} tokens × 2.7 元/百万 = {cost_out:.8f} 元")
print(f"  {'合计':<28}= {total:.8f} 元")
print(f"  {'（约合）':<26}= {total * Decimal(100):.4f} 分   （1 分 = 0.01 元）")

os.makedirs("out", exist_ok=True)
with open("out/chat_first_result.json", "w", encoding="utf-8") as f:
    json.dump(
        {
            "model": MODEL,
            "question": question,
            "content": resp.content,
            "fields": {k: (v if not isinstance(v, (dict, list)) else v) for k, v in fields},
            "usage": usage,
            "cost": {
                "price_in_per_mtoken": "0.8 CNY",
                "price_out_per_mtoken": "2.7 CNY",
                "input_tokens": tin,
                "output_tokens": tout,
                "cost_in_cny": float(cost_in),
                "cost_out_cny": float(cost_out),
                "total_cny": float(total),
            },
        },
        f,
        ensure_ascii=False,
        indent=2,
        default=str,
    )
print("\n完整结果已保存: out/chat_first_result.json")
