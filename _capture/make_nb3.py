import json
import os

OUT = r"C:\deep seek\uv-demo\langchain_basics.ipynb"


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
        "# LangChain 调用 DeepSeek：返回值长什么样\n"
        "\n"
        "`ChatOpenAI` 返回的是 `AIMessage`，本节逐个看：`repr` → `type` → `to_json()` → "
        "`content` → `type`。\n"
        "\n"
        "> `deepseek-flash` 是推理模型，`to_json()` 里能看到 `reasoning_tokens`，"
        "`content` 只有最终答案，思维链在 `response_metadata` / `additional_kwargs` 里。\n",
        "md-intro",
    ),
    code(
        "from langchain_openai import ChatOpenAI\n"
        "import os\n",
        "c-import",
    ),
    code(
        'llm = ChatOpenAI(\n'
        '    model="deepseek-flash",\n'
        '    api_key=os.getenv("DEEPSEEK_API_KEY"),\n'
        '    base_url="https://api.deepseek.com",\n'
        ")\n",
        "c-llm",
    ),
    code('resp = llm.invoke("用一句话解释什么是大语言模型")\n', "c-invoke"),
    code('print("响应:", resp)\n', "c-repr"),
    code('print("响应类型", type(resp))\n', "c-type"),
    code(
        "import json\n"
        'print("响应:", json.dumps(resp.to_json(), indent=2, ensure_ascii=False))\n',
        "c-json",
    ),
    code('print("文本内容:", resp.content)\n', "c-content"),
    code('print("消息类型:", resp.type)\n', "c-msgtype"),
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
print("written", OUT, os.path.getsize(OUT), "bytes,", len(cells), "cells")
