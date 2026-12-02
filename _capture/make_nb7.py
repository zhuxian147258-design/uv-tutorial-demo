"""构建并执行 Chapter 5 笔记本：response_format（结构化输出）。

用法（在 C:\\deep seek\\uv-demo 下执行）：
    $env:DEEPSEEK_API_KEY = [Environment]::GetEnvironmentVariable('DEEPSEEK_API_KEY','User')
    .\\.venv\\Scripts\\python.exe _capture\\make_nb7.py
"""
import os
import sys

import nbformat
from nbformat.v4 import new_code_cell, new_markdown_cell, new_notebook
from nbclient import NotebookClient

OUT = r"C:\deep seek\uv-demo\langchain_structured_output.ipynb"

cells = []


def md(text):
    cells.append(new_markdown_cell(text.strip("\n")))


def code(text):
    cells.append(new_code_cell(text.strip("\n")))


# ---------------------------------------------------------------- 标题
md(
    r"""
# Chapter 5 · response_format：让模型直接返回 Pydantic 对象

`create_agent(..., response_format=...)` 跑完一轮，直接从 `result["structured_response"]` 取强类型对象，
不用再 `json.loads` + 手写字段校验。

| 策略 | 机制 | 对模型的要求 | 本机 DeepSeek 实测 |
| --- | --- | --- | --- |
| `ToolStrategy` | 把 schema 伪装成一个工具，强制模型调用，`args` 就是字段 | 会 tool calling，且允许强制指定 `tool_choice` | ✅ 可用（需关闭思考模式） |
| `ProviderStrategy` | 走厂商原生 `response_format=json_schema` | 接口支持结构化输出 | ❌ 400，暂不支持 |

环境：`langchain 1.5.0` / `langchain-core 1.8.0` / `langchain-openai 1.7.4` / `pydantic 2.14.3` / 模型 `deepseek-flash`

> `agent_tool_demos.ipynb` 的 E 节只是顺手用了一下 `response_format`，本章把机制、约束、错误处理和两种策略拆开讲。
"""
)

# ---------------------------------------------------------------- 0 准备
md(
    r"""
## 0. 准备：依赖与模型

本章所有 agent 共用同一个 `llm`。这里比前几章多传了一个 `extra_body`，原因见下一小节。
"""
)

code(
    r"""
import json
import os
import time
from typing import Literal

import langchain
import langchain_core
import langchain_openai
import pydantic
from langchain.agents import create_agent
from langchain.agents.structured_output import (
    ProviderStrategy,
    StructuredOutputValidationError,
    ToolStrategy,
)
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field, model_validator

print("langchain      ", langchain.__version__)
print("langchain-core ", langchain_core.__version__)
print("langchain-openai", langchain_openai.__version__)
print("pydantic       ", pydantic.VERSION)
print("DEEPSEEK_API_KEY:", "已读取" if os.getenv("DEEPSEEK_API_KEY") else "缺失")
"""
)

code(
    r"""
llm = ChatOpenAI(
    model="deepseek-flash",
    api_key=os.getenv("DEEPSEEK_API_KEY"),
    base_url="https://api.deepseek.com",
    temperature=0,
    # 关键：ToolStrategy 要靠「强制 tool_choice」，deepseek-flash 的思考模式会拒绝，见下一节
    extra_body={"thinking": {"type": "disabled"}},
)
print("模型:", llm.model_name, "| 接口:", llm.openai_api_base)
"""
)

# ---------------------------------------------------------------- 坑
md(
    r"""
### 必踩的坑：思考模式不支持强制 `tool_choice`

`ToolStrategy` 的实现是：把 schema 变成一个以类名命名的工具，然后要求模型**必须**调用它（`tool_choice` 指到该工具）。
而 `deepseek-flash` 默认开着思考（reasoning），接口会直接回：

```
400 - Thinking mode does not support this tool_choice
```

两条解法：

1. 换非思考模型：`ChatOpenAI(model="deepseek-chat", ...)`；
2. 保留 `deepseek-flash`，用 `extra_body={"thinking": {"type": "disabled"}}` 关掉思考（本章采用）。

先把报错原样复现一遍，之后遇到同样的问题就知道根因在哪。
"""
)

code(
    r'''
class Echo(BaseModel):
    """演示用的极简 schema"""
    text: str = Field(description="复述用户说的话")


llm_thinking = ChatOpenAI(
    model="deepseek-flash",
    api_key=os.getenv("DEEPSEEK_API_KEY"),
    base_url="https://api.deepseek.com",
    temperature=0,
)  # 不传 extra_body → 思考模式开启

try:
    create_agent(model=llm_thinking, tools=[], response_format=Echo).invoke(
        {"messages": [{"role": "user", "content": "你好"}]}
    )
except Exception as exc:
    print("异常类型:", type(exc).__name__)
    print("异常信息:", str(exc)[:150])
'''
)

# ---------------------------------------------------------------- 1 最小例子
md(
    r"""
## 1. 最小例子：从一句话里抽联系方式

`Field(description=...)` 不是写给读代码的人看的：它会被序列化进工具 schema，就是模型拿到的「填写说明」。
"""
)

code(
    r'''
class ContactInfo(BaseModel):
    """联系信息"""
    name: str = Field(description="姓名")
    email: str = Field(description="邮箱")
    phone: str = Field(description="电话")


print(json.dumps(ContactInfo.model_json_schema(), ensure_ascii=False, indent=2))
'''
)

code(
    r"""
agent = create_agent(model=llm, tools=[], response_format=ContactInfo)

result = agent.invoke(
    {"messages": [{"role": "user", "content": "提取：张三, zhangsan@example.com, 13800138000"}]}
)

print("返回的 key:", list(result))
print("\n消息轨迹:")
for m in result["messages"]:
    print(f"  {m.type:8s} {type(m).__name__:16s} {str(m.content)[:60]!r}")
"""
)

code(
    r"""
for m in result["messages"]:
    for tc in getattr(m, "tool_calls", None) or []:
        print("tool_call 工具名:", tc["name"])
        print("tool_call 参数  :", json.dumps(tc["args"], ensure_ascii=False))
        print("tool_call id    :", tc["id"])

print("\nstructured_response:", result["structured_response"])
print("类型:", type(result["structured_response"]).__name__)
print("按字段取值:", result["structured_response"].name, "|", result["structured_response"].email)
"""
)

code(
    r"""
tool_msg = [m for m in result["messages"] if m.type == "tool"][-1]
print("tool_call_id :", tool_msg.tool_call_id)
print("tool content :", tool_msg.content)
"""
)

md(
    r"""
### 这条链路到底发生了什么

1. `ContactInfo` 被翻译成一个工具：工具名 = 类名，参数 schema = 三个字段（含 description）；
2. 模型这一轮不写自然语言，而是返回一个 `tool_call`，`args` 正好是 `{name, email, phone}`；
3. LangChain 拦截这个调用，**不执行任何真实函数**，只把 `args` 交给 pydantic 校验，生成 `ContactInfo` 实例；
4. 校验通过后写进 state 的 `structured_response`，并补一条 `ToolMessage`（内容形如 `Returning structured response: ...`）。

所以「结构化输出」本质上是一次被设计过的工具调用——这也解释了它为什么只要求模型会 tool calling。

另外注意：`response_format` 直接传类名时走的是 `AutoStrategy`——模型 profile 支持 `json_schema` 就选 `ProviderStrategy`，
否则落回 `ToolStrategy`。DeepSeek 没提供 profile，所以这里落到后者，轨迹里才会出现 `tool_call`。
"""
)

# ---------------------------------------------------------------- 2 约束 schema
md(
    r"""
## 2. 带约束的 schema：评分 / 情感 / 要点

- `ge=1, le=5` → JSON Schema 的 `minimum` / `maximum`
- `Literal["positive", "negative"]` → `enum`
- `list[str]` → 数组

模型看得见这些约束，但**看见不等于遵守**，真正兜底的是 pydantic 校验（第 3 节）。
"""
)

code(
    r'''
class ProductReview(BaseModel):
    """产品评论分析"""
    rating: int | None = Field(description="评分，1-5 的整数；无法判断时填 null", ge=1, le=5)
    sentiment: Literal["positive", "negative"] = Field(description="情感倾向")
    key_points: list[str] = Field(description="要点，每条尽量不超过 15 字")


print(json.dumps(ProductReview.model_json_schema(), ensure_ascii=False, indent=2))
'''
)

code(
    r"""
def analyze_one(comment: str) -> ProductReview:
    agent = create_agent(
        model=llm,
        tools=[],
        response_format=ToolStrategy(ProductReview, handle_errors=True),
    )
    result = agent.invoke({"messages": [{"role": "user", "content": f"分析评论：{comment}"}]})
    return result["structured_response"]


review = analyze_one("5星！物流快但有点贵")
print(review)
print("类型:", type(review).__name__)
print("rating:", review.rating, "| sentiment:", review.sentiment, "| key_points:", review.key_points)
"""
)

# ---------------------------------------------------------------- 3 handle_errors
md(
    r"""
## 3. `handle_errors`：模型填错字段时怎么办

| 取值 | 行为 |
| --- | --- |
| `True`（默认） | 捕获所有校验异常，把错误信息回填成 `ToolMessage`，让模型重填（多一轮调用） |
| `"自定义提示"` | 同上，但用你的文案代替原始异常文本 |
| `ValueError` / 异常元组 | 只对指定类型的异常重试，其他直接抛 |
| `Callable[[Exception], str]` | 自己拼重试提示，能拿到完整异常对象 |
| `False` | 不重试，直接抛 `StructuredOutputValidationError` |

为了稳定复现，这里用 `model_validator` 人为加一条约束：**评分必须 ≥ 4**。模型给 3 分就必然校验失败。
"""
)

code(
    r'''
class StrictReview(BaseModel):
    """演示用：rating 必须 >= 4，否则校验失败"""
    rating: int = Field(description="评分，1-5 的整数", ge=1, le=5)
    comment: str = Field(description="一句话总结")

    @model_validator(mode="after")
    def must_be_high(self):
        if self.rating < 4:
            raise ValueError("演示用校验：rating 必须 >= 4")
        return self
'''
)

code(
    r"""
def run_strict(handle_errors, tool_message_content=None):
    agent = create_agent(
        model=llm,
        tools=[],
        response_format=ToolStrategy(
            StrictReview,
            handle_errors=handle_errors,
            tool_message_content=tool_message_content,
        ),
    )
    return agent.invoke(
        {"messages": [{"role": "user", "content": "分析评论：一般般吧，凑合用，勉强3分"}]}
    )


ok = run_strict(True)
print("structured_response:", ok["structured_response"])
print("\n消息轨迹（注意两条 ToolMessage）:")
for m in ok["messages"]:
    print(f"  {m.type:8s} {str(m.content)[:95]!r}")
"""
)

code(
    r"""
try:
    run_strict(False)
except StructuredOutputValidationError as exc:
    print("捕获:", type(exc).__name__)
    print(str(exc)[:280])
"""
)

code(
    r"""
def repair(exc: Exception) -> str:
    return f"上一次输出没通过校验：{exc}。请把 rating 调到 4 或 5，再调用一次 StrictReview。"


ok2 = run_strict(repair, tool_message_content="已接受结构化结果")
print("structured_response:", ok2["structured_response"])
for m in ok2["messages"]:
    if m.type == "tool":
        print("tool:", str(m.content)[:110])
"""
)

md(
    r"""
`handle_errors=True` 的代价是**多一轮模型调用**：先失败、再带着错误信息重试。批量跑几千条评论时，这一轮会体现在延迟和账单上。
生产环境建议双保险：既开 `handle_errors=True` 让模型自救，又在外层 `except StructuredOutputValidationError` 兜底，别让一条脏数据打断整批任务。
"""
)

# ---------------------------------------------------------------- 4 序列化
md(
    r"""
## 4. 拿到对象之后：序列化与落库

`model_dump()` 给 Python 用，`model_dump_json()` 直接给数据库/接口用；`ensure_ascii=False` 才不会把中文转成 `\uXXXX`。
"""
)

code(
    r"""
print("model_dump()      :", review.model_dump())
print("model_dump_json() :", review.model_dump_json(ensure_ascii=False))
print("反序列化回来仍是对象:", ProductReview.model_validate_json(review.model_dump_json()).sentiment)

os.makedirs("out", exist_ok=True)
with open("out/chapter5_review.json", "w", encoding="utf-8") as f:
    f.write(review.model_dump_json(indent=2, ensure_ascii=False))
print("已写入 out/chapter5_review.json")
"""
)

# ---------------------------------------------------------------- 5 批量
md(
    r"""
## 5. 批量：一批评论 → 一组 dict

agent 只建一次，循环里换 `messages` 就行；每条评论是一轮独立对话，互不影响。
"""
)

code(
    r"""
def analyze_batch(comments: list[str]) -> list[dict]:
    agent = create_agent(
        model=llm,
        tools=[],
        response_format=ToolStrategy(ProductReview, handle_errors=True),
    )
    rows = []
    for c in comments:
        r = agent.invoke({"messages": [{"role": "user", "content": f"分析评论：{c}"}]})["structured_response"]
        rows.append(r.model_dump())
    return rows


comments = [
    "质量很差，用一天就坏了",
    "性价比很高，包装也精致",
    "东西不错，就是发货慢了点",
]

t0 = time.time()
rows = analyze_batch(comments)
print(f"耗时 {time.time() - t0:.1f}s\n")
for c, r in zip(comments, rows):
    print(f"{c}  ->  rating={r['rating']} | {r['sentiment']} | {r['key_points']}")

with open("out/chapter5_batch.json", "w", encoding="utf-8") as f:
    json.dump(rows, f, ensure_ascii=False, indent=2)
print("\n已写入 out/chapter5_batch.json")
"""
)

# ---------------------------------------------------------------- 6 ProviderStrategy
md(
    r"""
## 6. `ProviderStrategy`：走厂商原生结构化输出

`ProviderStrategy` 不玩工具调用，而是把 JSON Schema 直接塞进 `response_format`，由厂商的推理内核保证输出符合 schema
（`strict=True` 时连字段顺序、必填项、额外字段都管）。代价是**完全依赖模型侧能力**：DeepSeek 目前直接拒绝。
"""
)

code(
    r"""
try:
    create_agent(
        model=llm,
        tools=[],
        response_format=ProviderStrategy(ProductReview, strict=True),
    ).invoke({"messages": [{"role": "user", "content": "分析评论：5星！物流快但有点贵"}]})
except Exception as exc:
    print("ProviderStrategy 失败:", type(exc).__name__)
    print(str(exc)[:140])
"""
)

code(
    r"""
print("— 不用 agent，直接 with_structured_output —")
for method in ("json_schema", "function_calling"):
    try:
        so = llm.with_structured_output(ProductReview, method=method)
        print(f"{method:16s} ->", so.invoke("分析评论：5星！物流快但有点贵"))
    except Exception as exc:
        print(f"{method:16s} -> 失败: {str(exc)[:100]}")
"""
)

md(
    r"""
结论：在 DeepSeek 上，凡是「原生 json_schema」的路子都走不通——`ProviderStrategy`、
`with_structured_output(method="json_schema")` 都返回 `400 This response_format type is unavailable now`。
能用的只有工具调用路线：`ToolStrategy`、`with_structured_output(method="function_calling")`。

换到 OpenAI / Qwen(DashScope) / Gemini 这类支持 `json_schema` 的模型时，`ProviderStrategy` 才值得作为首选。
"""
)

# ---------------------------------------------------------------- 7 成本
md(
    r"""
## 7. 两条路线的真实开销

同样的评论、同样的 schema 各跑一次。两者底层都是「模型发起一次工具调用」，所以 token 基本一致；
差别只在 `ToolStrategy` 多了一个 agent 图的状态和一条 `ToolMessage` 上下文，延迟则主要受网络抖动影响。
真正会多花一轮 LLM 调用的，是**校验失败触发重试**的时候。
"""
)

code(
    r"""
def usage_of(messages) -> tuple[int, int]:
    tin = tout = 0
    for m in messages:
        u = getattr(m, "usage_metadata", None) or {}
        tin += u.get("input_tokens", 0) or 0
        tout += u.get("output_tokens", 0) or 0
    return tin, tout


q = "分析评论：5星！物流快但有点贵"

t0 = time.time()
r1 = create_agent(model=llm, tools=[], response_format=ToolStrategy(ProductReview)).invoke(
    {"messages": [{"role": "user", "content": q}]}
)
t1 = time.time() - t0
tin, tout = usage_of(r1["messages"])
print(f"ToolStrategy + agent   : {t1:5.2f}s | 输入 {tin:4d} / 输出 {tout:4d} tokens | {r1['structured_response']}")

t0 = time.time()
raw = llm.with_structured_output(ProductReview, method="function_calling", include_raw=True).invoke(q)
t2 = time.time() - t0
u = raw["raw"].usage_metadata or {}
print(f"function_calling 单次  : {t2:5.2f}s | 输入 {u.get('input_tokens'):4d} / 输出 {u.get('output_tokens'):4d} tokens | {raw['parsed']}")
"""
)

md(
    r"""
### 怎么选

| 场景 | 建议 |
| --- | --- |
| 模型支持 `json_schema`（OpenAI、Qwen、Gemini…） | `ProviderStrategy(strict=True)`，约束最硬、少一次工具往返 |
| 模型只支持 tool calling（DeepSeek、多数开源模型） | `ToolStrategy(schema, handle_errors=True)` |
| 单次抽取，不需要 agent 的工具/记忆 | `llm.with_structured_output(schema, method="function_calling")` |
| 需要先查工具、最后再给结构化结论 | `create_agent(tools=[...], response_format=ToolStrategy(schema))` |
| 输出要求 100% 合法 | 无论哪种策略，外层都 `try/except StructuredOutputValidationError` |
"""
)

# ---------------------------------------------------------------- 8 小结
md(
    r"""
## 8. 小结

- 结构化结果的取法固定：`result["structured_response"]`，类型就是你传进去的 Pydantic 类；
- `ToolStrategy` = 「schema 变工具 + 强制 tool_call」，所以只要求模型会 tool calling；
- `deepseek-flash` 的思考模式拒绝强制 `tool_choice`：关思考（`extra_body={"thinking": {"type": "disabled"}}`）或换 `deepseek-chat`；
- `ge / le / Literal / description` 都会进 schema，但真正的守门人是 pydantic；`handle_errors=True` 让模型重填，代价是多一轮调用；
- DeepSeek 不支持 `json_schema`：`ProviderStrategy`、`with_structured_output(method="json_schema")` 都是 400。

练习：

1. 给 `ProductReview` 加 `pros: list[str]` / `cons: list[str]`，要求各至少一条，拿 10 条真实评论统计失败率；
2. 同一批数据分别用 `handle_errors=True` 和 `handle_errors="请只输出 1-5 的整数评分"` 跑，比较 token 消耗；
3. 用 `ToolStrategy(Union[A, B])` 让 agent 自己判断该返回哪种结构（两个类名会变成两个工具名，选错会触发重试）。
"""
)

# ---------------------------------------------------------------- 组装
nb = new_notebook(cells=cells)
nb.metadata = {
    "kernelspec": {"display_name": "uv-demo (Python 3.12.16)", "language": "python", "name": "uv-demo"},
    "language_info": {
        "codemirror_mode": {"name": "ipython", "version": 3},
        "file_extension": ".py",
        "mimetype": "text/x-python",
        "name": "python",
        "nbconvert_exporter": "python",
        "pygments_lexer": "ipython3",
        "version": "3.12.16",
    },
}

if not os.getenv("DEEPSEEK_API_KEY"):
    sys.exit("DEEPSEEK_API_KEY 未设置，先导出用户级变量再运行。")

print(f"cells: {len(cells)}，开始执行…")
client = NotebookClient(nb, timeout=300, kernel_name="uv-demo", resources={"metadata": {"path": "."}})
client.execute()

with open(OUT, "w", encoding="utf-8") as f:
    nbformat.write(nb, f)
print("已保存", OUT)

# 回显输出，便于核对
for i, cell in enumerate(nb.cells):
    if cell.cell_type != "code":
        continue
    outs = []
    for o in cell.outputs:
        if o.output_type == "stream":
            outs.append(o.text)
        elif o.output_type == "error":
            outs.append(f"[ERROR] {o.ename}: {o.evalue}")
    text = "".join(outs).strip()
    if text:
        print(f"\n----- cell {i} (exec {cell.execution_count}) -----")
        print(text[:1200])
