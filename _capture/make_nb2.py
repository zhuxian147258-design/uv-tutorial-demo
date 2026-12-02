import json
import os

OUT = r"C:\deep seek\uv-demo\llm_demos.ipynb"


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


cells = []

cells.append(md(
    "# 大模型调用六种典型场景（DeepSeek / OpenAI 兼容协议）\n\n"
    "0. 准备 client\n"
    "1. 采样参数：temperature / presence_penalty / repetition_penalty\n"
    "2. 让模型返回结构化 JSON\n"
    "3. 多轮对话（messages 里带 assistant 历史）\n"
    "4. Prompt 模板 + 批量处理\n"
    "5. System Prompt 控制长文生成\n"
    "6. 文本分类 + 打印思维链（reasoning_content）\n\n"
    "> 说明：`deepseek-flash` 是**推理模型**，返回里带 `reasoning_content`（思维链），\n"
    "> 因此 temperature 这类采样参数对最终文本的影响会被思维链稀释，属正常现象；\n"
    "> 换 provider 只需改 `base_url` / `api_key` / `model` 三行。\n",
    "md-title",
))

cells.append(code(
    "import os\n"
    "import json\n"
    "from openai import OpenAI\n"
    "\n"
    "client = OpenAI(\n"
    '    api_key=os.getenv("DEEPSEEK_API_KEY"),\n'
    '    base_url="https://api.deepseek.com",\n'
    ")\n"
    'MODEL = "deepseek-flash"\n',
    "c-setup",
))

# ---------- 1. 采样参数 ----------
cells.append(md(
    "## 1. 采样参数\n"
    "\n"
    "`temperature` 取 [0, 2]：越大越发散，越小越保守。\n"
    "`presence_penalty` 取 [-2, 2]：正值惩罚已经出现过的词，降低重复。\n"
    "`repetition_penalty` 是部分厂商扩展参数，OpenAI 协议里如实现在 `extra_body` 中。\n",
    "md-1",
))

cells.append(code(
    "completion = client.chat.completions.create(\n"
    "    model=MODEL,\n"
    "    messages=[\n"
    '        {"role": "system", "content": "You are a helpful assistant."},\n'
    '        {"role": "user", "content": "描述一个春暖花开的场景。"},\n'
    "    ],\n"
    "    max_tokens=300,\n"
    "    temperature=0.7,   # [0,2]，越大越发散，越小越保守\n"
    ")\n"
    "print(completion.choices[0].message.content)\n",
    "c-temp07",
))

cells.append(code(
    "completion = client.chat.completions.create(\n"
    "    model=MODEL,\n"
    "    messages=[\n"
    '        {"role": "system", "content": "You are a helpful assistant."},\n'
    '        {"role": "user", "content": "描述一个春暖花开的场景。"},\n'
    "    ],\n"
    "    max_tokens=300,\n"
    "    temperature=1.9,   # 同一 prompt，把温度拉到接近上限\n"
    ")\n"
    "print(completion.choices[0].message.content)\n",
    "c-temp19",
))

cells.append(code(
    "# presence_penalty：控制生成文本时的内容重复度，取值 [-2.0, 2.0]\n"
    "# 正值降低重复度，负值增加重复度\n"
    "completion = client.chat.completions.create(\n"
    "    model=MODEL,\n"
    "    messages=[\n"
    '        {"role": "system", "content": "You are a helpful assistant."},\n'
    '        {"role": "user", "content": "描述一个春暖花开的场景。"},\n'
    "    ],\n"
    "    max_tokens=300,\n"
    "    temperature=0.7,\n"
    "    presence_penalty=-2,\n"
    ")\n"
    "print(completion.choices[0].message.content)\n",
    "c-presence",
))

cells.append(code(
    "# repetition_penalty：提高它会降低模型生成时的重复度，1.0 表示不做惩罚\n"
    "completion = client.chat.completions.create(\n"
    "    model=MODEL,\n"
    "    messages=[\n"
    '        {"role": "system", "content": "You are a helpful assistant."},\n'
    '        {"role": "user", "content": "描述一个春暖花开的场景。"},\n'
    "    ],\n"
    "    max_tokens=300,\n"
    "    temperature=0.7,\n"
    '    extra_body={"repetition_penalty": 1.5},\n'
    ")\n"
    "print(completion.choices[0].message.content)\n",
    "c-rep",
))

# ---------- 2. JSON ----------
cells.append(md(
    "## 2. 让模型返回结构化 JSON\n"
    "\n"
    "靠 prompt 约束输出格式，再用 `json.loads` 反序列化成 Python 对象。\n",
    "md-2",
))

cells.append(code(
    'prompt = """\n'
    "生成一个由三个学生考试分数信息所组成的列表，以JSON格式进行返回。\n"
    "JSON列表里的每个元素包含以下信息：\n"
    "student_number、student_name、student_marks、phone。\n"
    "所有信息都是字符串。\n"
    "除了JSON之外，不要输出任何额外的文本。\"\"\"\n"
    "\n"
    "completion = client.chat.completions.create(\n"
    "    model=MODEL,\n"
    "    messages=[\n"
    '        {"role": "system", "content": prompt},\n'
    "    ],\n"
    ")\n"
    "\n"
    "content = completion.choices[0].message.content\n"
    "print(completion.choices[0].message.content)\n",
    "c-json",
))

cells.append(code(
    "print(json.loads(content))\n",
    "c-json-loads",
))

# ---------- 3. 多轮对话 ----------
cells.append(md(
    "## 3. 多轮对话\n"
    "\n"
    "API 本身无状态，多轮靠把历史 assistant 回复一并放回 `messages`。\n",
    "md-3",
))

cells.append(code(
    "response = client.chat.completions.create(\n"
    "    model=MODEL,\n"
    "    messages=[\n"
    '        {"role": "user", "content": "该组中的奇数加起来为偶数: 1、2、3、4、5、6、7, 对吗？"},\n'
    '        {"role": "assistant", "content": "所有奇数相加等于16。答案为是。"},\n'
    '        {"role": "user", "content": "该组中的奇数加起来为偶数: 17、10、19、4、8、12、24、3, 对吗？"},\n'
    '        {"role": "assistant", "content": "所有奇数相加等于39。答案为否。"},\n'
    '        {"role": "user", "content": "该组中的奇数加起来为偶数: 15、12、5、3、72、17、1, 对吗？"},\n'
    "    ],\n"
    ")\n"
    "print(response.choices[0].message.content)\n",
    "c-multi",
))

# ---------- 4. 模板 + 批量 ----------
cells.append(md(
    "## 4. Prompt 模板 + 批量处理\n"
    "\n"
    "把 prompt 写成带 `{变量}` 的模板，循环 `format` + 调用，适合批处理。\n",
    "md-4",
))

cells.append(code(
    'def get_response(prompt, model=MODEL):\n'
    "    if isinstance(prompt, list):\n"
    "        response = client.chat.completions.create(model=model, messages=prompt)\n"
    "    else:\n"
    '        response = client.chat.completions.create(\n'
    "            model=model, messages=[{\"role\": \"user\", \"content\": prompt}]\n"
    "        )\n"
    "    return response.choices[0].message.content\n"
    "\n"
    'product_review1 = """\n'
    "刚刚在迪卡侬入手了一件基础款运动T恤，性价比确实很高——不到百元的价格，面料透气速干，缝线工整，版型宽松适合运动，细节也很实用，比如反光条和无感印刷标签。\n"
    '"""\n'
    "\n"
    'product_review2 = """\n'
    "刚刚在nike入手了一件基础款运动T恤，垃圾。\n"
    '"""\n'
    "\n"
    "pr_list = [product_review1, product_review2]\n"
    "\n"
    'prompt_template = """\n'
    "你的任务是为用户对产品的评价生成简要总结。\n"
    "请把总结主要分为两个方面，产品的优点，以及产品的缺点，并以Markdown列表形式展示，格式要求：\n"
    "- 优点\n"
    "- 缺点\n"
    "\n"
    "用户的评价内容会以三个#符号进行包围。\n"
    "\n"
    "###\n"
    "{product_review}\n"
    '###\n'
    '"""\n',
    "c-template",
))

cells.append(code(
    "for i, product_review in enumerate(pr_list):\n"
    "    product_prompt = prompt_template.format(product_review=product_review)\n"
    "    response = get_response(product_prompt)\n"
    '    print(f"Review {i+1}:")\n'
    "    print(response)\n"
    '    print("-" * 50)\n',
    "c-batch",
))

# ---------- 5. system prompt ----------
cells.append(md(
    "## 5. System Prompt 控制长文生成\n"
    "\n"
    "把「目标读者、结构要求、语气、注意事项」写进 system，模型就按套路产出长文。\n",
    "md-5",
))

cells.append(code(
    'system_prompt = """\n'
    "目标读者是30到45岁之间的商务人士，他们比较关注健康监测和工作效率提升功能。\n"
    "\n"
    "测评应包含以下部分：\n"
    "1、引人入胜的开场（介绍产品背景和测评目的）\n"
    "2、外观设计评价（材质、舒适度、屏幕表现）\n"
    "3、核心功能测试（健康监测、通知管理、运动追踪）\n"
    "4、电池续航表现（不同使用场景下的实测结果）\n"
    "5、性价比分析（与同价位竞品对比）\n"
    "6、明确的适用人群推荐和购买建议\n"
    "\n"
    "语气应该专业且平易近人，使用第一人称叙述，穿插个人使用体验。避免过度使用技术术语，但应该包含必要的参数数据以及支持观点。\n"
    "\n"
    "特别注意：\n"
    "1、确保评价有理有据，避免无实际依据的夸张表述。\n"
    "2、客观指出产品的不足之处，不回避缺点。\n"
    "3、在结论部分提供清晰的使用场景建议，而不是简单的推荐与不推荐。\n"
    '"""\n'
    "\n"
    "\n"
    "def get_completion(system_prompt, user_prompt, model=MODEL):\n"
    "    response = client.chat.completions.create(\n"
    "        model=model,\n"
    "        messages=[\n"
    '            {"role": "system", "content": system_prompt},\n'
    '            {"role": "user", "content": user_prompt},\n'
    "        ],\n"
    "    )\n"
    "    return response.choices[0].message.content\n"
    "\n"
    "\n"
    'user_prompt = "请帮我写一篇关于最新款智能手机\'苹果18\'的测评文章，按照上述要求进行详细评价。"\n'
    "\n"
    "review_result = get_completion(system_prompt, user_prompt)\n"
    "print(review_result)\n",
    "c-system",
))

# ---------- 6. 分类 ----------
cells.append(md(
    "## 6. 文本分类 + 打印思维链\n"
    "\n"
    "封闭类别分类：把候选类别拼进 prompt，要求只输出类别名。\n"
    "推理模型还能把 `reasoning_content` 打出来，看清它是怎么判断的。\n",
    "md-6",
))

cells.append(code(
    "def classifier(client, prompt, model=MODEL):\n"
    "    response = client.chat.completions.create(\n"
    "        model=model, messages=[{\"role\": \"user\", \"content\": prompt}]\n"
    "    )\n"
    "    msg = response.choices[0].message\n"
    "    reasoning = getattr(msg, \"reasoning_content\", None)\n"
    "    if reasoning:\n"
    '        print("Reasoning Content:", reasoning)\n'
    "    return msg.content\n"
    "\n"
    "\n"
    'q1 = "我刚买的智能手表无法同步我的日历，我应该怎么办？"\n'
    'q2 = "手表的电池可以持续多久？"\n'
    'q3 = "品牌的手表和ABC品牌的手表相比，有什么特别的功能吗？"\n'
    'q4 = "安装智能手表的软件更新后，手表变得很慢，这是啥原因？"\n'
    'q5 = "请问手表标准版和豪华版的售价分别是多少？还有没有进行中的促销活动？"\n'
    "\n"
    "q_list = [q1, q2, q3, q4, q5]\n"
    "\n"
    'category_list = ["产品规格", "使用咨询", "功能比较", "用户反馈", "价格查询", "故障问题", "其它"]\n'
    "\n"
    'classify_prompt_template = """\n'
    "你的任务是为用户对产品的疑问进行分类。\n"
    "请仔细阅读用户的问题内容，给出所属类别。类别应该是这里面的其中一个：{categories}。\n"
    "直接输出所属类别，不要有任何额外的描述或补充内容。\n"
    "用户的问题内容会以三个#符号进行包围。\n"
    "\n"
    "###\n"
    "{question}\n"
    '###\n'
    '"""\n',
    "c-classify-def",
))

cells.append(code(
    "for q in q_list:\n"
    "    formatted_prompt = classify_prompt_template.format(\n"
    '        categories=", ".join(category_list),\n'
    "        question=q,\n"
    "    )\n"
    "\n"
    "    response = classifier(client, formatted_prompt)\n"
    "\n"
    '    print(f"问题: {q}")\n'
    '    print(f"分类结果: {response}")\n'
    '    print("-" * 50)\n',
    "c-classify-loop",
))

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
