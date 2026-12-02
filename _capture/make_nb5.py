import json
import os

OUT = r"C:\deep seek\uv-demo\langchain_tools.ipynb"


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
        "# LangChain 工具调用（Function Calling）完整链路\n"
        "\n"
        "1. 用 `@tool` 定义工具 → `llm.bind_tools()`\n"
        "2. 第一轮：模型不直接回答，而是返回 `tool_calls`\n"
        "3. 本地执行工具，把结果包成 `ToolMessage` 追加进对话\n"
        "4. 第二轮：把工具结果喂回模型，拿到自然语言最终答复\n",
        "md-intro",
    ),
    code(
        "import json\n"
        "import os\n"
        "\n"
        "from langchain_core.tools import tool\n"
        "from langchain_core.messages import ToolMessage, HumanMessage\n"
        "from langchain_openai import ChatOpenAI\n",
        "c-import",
    ),
    md("## 1. 定义工具", "md-tool"),
    code(
        '@tool\n'
        "def get_weather(city: str) -> str:\n"
        '    """查询指定城市当天的天气情况。必须传入城市名称，例如：北京。"""\n'
        "    # 真实项目里这里换成 requests/数据库查询；演示用假数据\n"
        "    data = {\n"
        '        "北京": "晴，25℃，西北风 2 级，空气质量良",\n'
        '        "上海": "多云，22℃，东南风 3 级，有短时阵雨",\n'
        "    }\n"
        '    return data.get(city, f"{city}：暂无该城市数据")\n'
        "\n"
        "\n"
        "print('工具名 :', get_weather.name)\n"
        "print('工具描述:', get_weather.description)\n"
        "print('入参 schema:', json.dumps(get_weather.args, ensure_ascii=False))\n",
        "c-tool",
    ),
    md("## 2. 绑定工具并发起第一轮对话", "md-bind"),
    code(
        "llm = ChatOpenAI(\n"
        '    model="deepseek-flash",\n'
        '    api_key=os.getenv("DEEPSEEK_API_KEY"),\n'
        '    base_url="https://api.deepseek.com",\n'
        "    temperature=0,\n"
        ")\n"
        "llm_with_tools = llm.bind_tools([get_weather])\n"
        "\n"
        'messages = [HumanMessage("北京天气怎么样？")]\n'
        "resp1 = llm_with_tools.invoke(messages)\n"
        "\n"
        "print('resp1.type      :', resp1.type)\n"
        "print('resp1.content   :', repr(resp1.content))\n"
        "print('resp1.tool_calls:')\n"
        "print(json.dumps(resp1.tool_calls, ensure_ascii=False, indent=2))\n"
        "print('finish_reason   :', resp1.response_metadata.get('finish_reason'))\n",
        "c-first",
    ),
    md(
        "## 3. 本地执行工具，结果包成 ToolMessage\n"
        "\n"
        "注意 `tool_call_id` 必须回填模型的 `tc[\"id\"]`，否则第二轮会被拒。\n",
        "md-exec",
    ),
    code(
        "tools_by_name = {get_weather.name: get_weather}   # 3. 名字 -> 工具对象\n"
        "\n"
        "messages = [HumanMessage('北京天气怎么样？'), resp1]\n"
        "\n"
        "for tc in resp1.tool_calls:\n"
        '    print(f"\\n>>> 调用 {tc[\'name\']}({tc[\'args\']})  id={tc[\'id\']}")\n'
        '    tool_output = tools_by_name[tc["name"]].invoke(tc["args"])\n'
        '    print("    工具返回:", tool_output)\n'
        '    messages.append(ToolMessage(content=str(tool_output), tool_call_id=tc["id"]))\n'
        "\n"
        "print('\\n消息序列：')\n"
        "for m in messages:\n"
        '    print(f"  - {m.type:8s} {type(m).__name__}")\n',
        "c-exec",
    ),
    md("## 4. 把工具结果回传模型，得到自然语言答复", "md-final"),
    code(
        "final = llm_with_tools.invoke(messages)\n"
        "print('最终答复:')\n"
        "print(final.content)\n"
        "\n"
        "u = final.response_metadata.get('token_usage', {})\n"
        "print(f'\\n本轮 token：输入 {u.get(\"prompt_tokens\")} / 输出 {u.get(\"completion_tokens\")} / 合计 {u.get(\"total_tokens\")}')\n",
        "c-final",
    ),
    md("## 5. ToolMessage 的字段", "md-tm"),
    code(
        "tm = [m for m in messages if m.type == 'tool'][-1]\n"
        "for name in ('type', 'content', 'tool_call_id', 'name', 'additional_kwargs', 'response_metadata'):\n"
        "    print(f'{name:20s} = {getattr(tm, name, None)!r}')\n",
        "c-tm",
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
print("written", OUT, os.path.getsize(OUT), "bytes,", len(cells), "cells")
