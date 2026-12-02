import json
import os

OUT = r"C:\deep seek\uv-demo\chat_first.ipynb"


def code(src, cid):
    return {
        "cell_type": "code",
        "execution_count": None,
        "id": cid,
        "metadata": {},
        "outputs": [],
        "source": src.splitlines(keepends=True),
    }


def md(src, cid):
    return {
        "cell_type": "markdown",
        "id": cid,
        "metadata": {},
        "source": src.splitlines(keepends=True),
    }


cells = [
    md(
        "# 第一次对话（DeepSeek API）\n"
        "\n"
        "用 `openai` SDK 以 OpenAI 兼容协议调用 DeepSeek，逐字段打印返回结果，"
        "并按 **输入 0.8 元/百万 tokens、输出 2.7 元/百万 tokens** 计费。\n",
        "md-intro",
    ),
    code(
        "import os\n"
        "from openai import OpenAI\n",
        "c-import",
    ),
    code(
        "client = OpenAI(\n"
        '    # Key 已注册到用户环境变量 DEEPSEEK_API_KEY；若没有，请替换为 api_key="sk-xxx"\n'
        '    api_key=os.getenv("DEEPSEEK_API_KEY"),\n'
        '    base_url="https://api.deepseek.com",\n'
        ")\n",
        "c-client",
    ),
    code(
        "completion = client.chat.completions.create(\n"
        "    # 模型列表: https://api-docs.deepseek.com/zh-cn/quick_start/pricing\n"
        '    model="deepseek-flash",\n'
        "    messages=[\n"
        '        {"role": "system", "content": "You are a helpful assistant."},\n'
        '        {"role": "user", "content": "你是谁？"},\n'
        "    ],\n"
        ")\n",
        "c-create",
    ),
    code("print(completion.model_dump_json())\n", "c-json"),
    code("print(completion.id)\n", "c-id"),
    code("print(completion.choices)\n", "c-choices"),
    code("print(completion.choices[0].message.content)\n", "c-content"),
    code("print(completion.usage)\n", "c-usage"),
    code(
        "completion_tokens = completion.usage.completion_tokens\n"
        "prompt_tokens = completion.usage.prompt_tokens\n"
        "total_tokens = completion.usage.total_tokens\n"
        "\n"
        "input_cost = prompt_tokens/1000000*0.8\n"
        "print_cost = completion_tokens/1000000*2.7\n"
        "\n"
        'print(f"本次调用消耗token数量为: {total_tokens}, 其中耗费输入消耗: {input_cost:.10f}元, 输出消耗: {print_cost:.10f}元")\n',
        "c-cost",
    ),
]

nb = {
    "cells": cells,
    "metadata": {
        "kernelspec": {
            "display_name": "uv-demo (Python 3.12.16)",
            "language": "python",
            "name": "uv-demo",
        },
        "language_info": {
            "name": "python",
            "version": "3.12.16",
            "mimetype": "text/x-python",
            "codemirror_mode": {"name": "ipython", "version": 3},
            "pygments_lexer": "ipython3",
            "nbconvert_exporter": "python",
            "file_extension": ".py",
        },
    },
    "nbformat": 4,
    "nbformat_minor": 5,
}

with open(OUT, "w", encoding="utf-8") as f:
    json.dump(nb, f, ensure_ascii=False, indent=1)
print("written", OUT, os.path.getsize(OUT), "bytes")
