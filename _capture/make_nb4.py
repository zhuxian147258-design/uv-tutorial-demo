import json
import os

OUT = r"C:\deep seek\uv-demo\langchain_chat_cost.ipynb"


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
        "# LangChain 对话 + 字段逐个打印 + 计费\n"
        "\n"
        "1. 用 `ChatOpenAI` 调 DeepSeek，拿到 `AIMessage`\n"
        "2. 把返回结果的每个字段逐一打印\n"
        "3. 取 token 用量，按 **输入 0.8 元 / 输出 2.7 元每百万 tokens** 算钱\n",
        "md-intro",
    ),
    code(
        "import os\n"
        "import json\n"
        "from decimal import Decimal\n"
        "from langchain_openai import ChatOpenAI\n"
        "\n"
        "PRICE_IN = Decimal('0.8') / Decimal(1_000_000)   # 元 / 输入 token\n"
        "PRICE_OUT = Decimal('2.7') / Decimal(1_000_000)  # 元 / 输出 token\n"
        "\n"
        "llm = ChatOpenAI(\n"
        '    model="deepseek-flash",\n'
        '    api_key=os.getenv("DEEPSEEK_API_KEY"),\n'
        '    base_url="https://api.deepseek.com",\n'
        "    temperature=0,\n"
        "    max_tokens=256,\n"
        ")\n"
        "print('模型:', llm.model_name, '| 接口:', llm.openai_api_base)\n",
        "c-setup",
    ),
    code(
        'question = "用一句话解释什么是大语言模型，并说明你是谁训练的。"\n'
        "print('用户提问:', question)\n"
        "resp = llm.invoke(question)\n",
        "c-invoke",
    ),
    md("## 一、返回结果的字段逐一打印", "md-fields"),
    code(
        "FIELDS = [\n"
        '    ("type", "消息角色类型"),\n'
        '    ("name", "消息名（未命名为 None）"),\n'
        '    ("id", "LangChain 本次运行 id"),\n'
        '    ("content", "最终文本内容"),\n'
        '    ("additional_kwargs", "额外参数（refusal 等）"),\n'
        '    ("response_metadata", "服务端原始元信息（含 token_usage）"),\n'
        '    ("usage_metadata", "LangChain 归一化的用量"),\n'
        '    ("tool_calls", "工具调用"),\n'
        '    ("invalid_tool_calls", "非法工具调用"),\n'
        "]\n"
        "\n"
        "for i, (name, desc) in enumerate(FIELDS, 1):\n"
        "    value = getattr(resp, name, '<不存在>')\n"
        '    if isinstance(value, (dict, list)):\n'
        "        shown = json.dumps(value, ensure_ascii=False, indent=2, default=str)\n"
        "    else:\n"
        "        shown = repr(value)\n"
        '    print(f"\\n[{i}] {name}  —— {desc}")\n'
        "    print(shown)\n",
        "c-fields",
    ),
    md("## 二、token 用量", "md-tokens"),
    code(
        "usage = resp.response_metadata.get('token_usage', {})\n"
        "tin = int(usage.get('prompt_tokens') or 0)      # 输入\n"
        "tout = int(usage.get('completion_tokens') or 0) # 输出（含 reasoning）\n"
        "ttotal = int(usage.get('total_tokens') or (tin + tout))\n"
        "\n"
        "print(f'输入 prompt_tokens     = {tin}')\n"
        "print(f'输出 completion_tokens = {tout}')\n"
        "print(f'合计 total_tokens      = {ttotal}')\n"
        "print(f'其中 reasoning_tokens  = {usage.get(\"completion_tokens_details\", {}).get(\"reasoning_tokens\")}')\n"
        "print(f'缓存命中 cache_hit     = {usage.get(\"prompt_cache_hit_tokens\")}')\n"
        "print(f'缓存未命中 cache_miss  = {usage.get(\"prompt_cache_miss_tokens\")}')\n",
        "c-tokens",
    ),
    md("## 三、费用计算（0.8 / 2.7 元每百万 tokens）", "md-cost"),
    code(
        "cost_in = Decimal(tin) * PRICE_IN\n"
        "cost_out = Decimal(tout) * PRICE_OUT\n"
        "cost_all = cost_in + cost_out\n"
        "\n"
        "print(f'输入：{tin} tokens × 0.8 元/百万  = {cost_in:.8f} 元')\n"
        "print(f'输出：{tout} tokens × 2.7 元/百万 = {cost_out:.8f} 元')\n"
        "print(f'合计：{cost_all:.8f} 元  （约 {cost_all * 100:.4f} 分）')\n"
        "print()\n"
        "print(f'本次对话消耗 token 数量为: {ttotal}，'\n"
        "      f'其中输入消耗: {cost_in:.10f} 元，输出消耗: {cost_out:.10f} 元，'\n"
        "      f'总计: {cost_all:.10f} 元')\n",
        "c-cost",
    ),
    md("## 四、结果留存", "md-save"),
    code(
        "os.makedirs('out', exist_ok=True)\n"
        "record = {\n"
        "    'model': 'deepseek-flash',\n"
        "    'question': question,\n"
        "    'content': resp.content,\n"
        "    'fields': {name: getattr(resp, name, None) for name, _ in FIELDS},\n"
        "    'usage': usage,\n"
        "    'cost': {\n"
        "        'price_in_per_mtoken': '0.8 CNY',\n"
        "        'price_out_per_mtoken': '2.7 CNY',\n"
        "        'input_tokens': tin,\n"
        "        'output_tokens': tout,\n"
        "        'cost_in_cny': float(cost_in),\n"
        "        'cost_out_cny': float(cost_out),\n"
        "        'cost_total_cny': float(cost_all),\n"
        "    },\n"
        "}\n"
        "with open('out/langchain_first_result.json', 'w', encoding='utf-8') as f:\n"
        "    json.dump(record, f, ensure_ascii=False, indent=2, default=str)\n"
        "print('已保存: out/langchain_first_result.json')\n",
        "c-save",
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
