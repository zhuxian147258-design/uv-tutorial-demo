import json
import os

OUT = r"C:\deep seek\uv-demo\agent_tool_demos.ipynb"


def code(src, cid):
    return {"cell_type": "code", "execution_count": None, "id": cid,
            "metadata": {}, "outputs": [], "source": src.splitlines(keepends=True)}


def md(src, cid):
    return {"cell_type": "markdown", "id": cid, "metadata": {},
            "source": src.splitlines(keepends=True)}


cells = []

cells.append(md(
    "# 工具调用 · 六种写法对照（DeepSeek / 高德）\n"
    "\n"
    "| 节 | 写法 | 关键点 |\n"
    "| --- | --- | --- |\n"
    "| A | 原生 OpenAI SDK + 手写 JSON Schema | 自己维护 while 循环、tool 消息回填 |\n"
    "| B | LangChain `@tool` + `bind_tools` | `resp.tool_calls` / `ToolMessage` |\n"
    "| C | `create_agent` | 一行创建 agent，自动跑完工具循环 |\n"
    "| D | `create_agent` + `temperature` | 采样参数对比 |\n"
    "| E | `create_agent` + `response_format` | Pydantic 结构化输出（需关思考） |\n"
    "| F | `create_agent` + `InMemorySaver` | `thread_id` 多轮记忆 |\n",
    "md-intro",
))

# ---------------- A ----------------
cells.append(md("## A. 原生 SDK：手写 function calling（真实高德 POI）", "md-a"))
cells.append(code(
    "from openai import OpenAI\n"
    "import json\n"
    "import os\n"
    "import requests\n"
    "\n"
    "client = OpenAI(\n"
    '    api_key=os.getenv("DEEPSEEK_API_KEY"),\n'
    '    base_url="https://api.deepseek.com",\n'
    ")\n"
    "AMAP_KEY = os.getenv(\"AMAP_KEY\")\n"
    "print('AMAP_KEY 已配置:', bool(AMAP_KEY))\n",
    "a-client",
))
cells.append(code(
    "tools = [\n"
    "    {\n"
    '        "type": "function",\n'
    '        "function": {\n'
    '            "name": "get_location_coordinate",\n'
    '            "description": "根据 POI 名称，获取 POI 的经纬度坐标",\n'
    '            "parameters": {\n'
    '                "type": "object",\n'
    '                "properties": {\n'
    '                    "location": {"type": "string", "description": "POI 名称，必须是中文"},\n'
    '                    "city": {"type": "string", "description": "POI 所在的城市名，必须是中文"},\n'
    "                },\n"
    '                "required": ["location", "city"],\n'
    "            },\n"
    "        },\n"
    "    },\n"
    "    {\n"
    '        "type": "function",\n'
    '        "function": {\n'
    '            "name": "search_nearby_pois",\n'
    '            "description": "搜索给定坐标附近的 POI",\n'
    '            "parameters": {\n'
    '                "type": "object",\n'
    '                "properties": {\n'
    '                    "longitude": {"type": "string", "description": "中心点的经度"},\n'
    '                    "latitude": {"type": "string", "description": "中心点的纬度"},\n'
    '                    "keyword": {"type": "string", "description": "目标 POI 的关键字（如 咖啡、酒店）"},\n'
    "                },\n"
    '                "required": ["longitude", "latitude", "keyword"],\n'
    "            },\n"
    "        },\n"
    "    },\n"
    "]\n"
    "print('工具数:', len(tools), [t['function']['name'] for t in tools])\n",
    "a-schema",
))
cells.append(code(
    "def get_location_coordinate(location, city):\n"
    '    url = f"https://restapi.amap.com/v3/geocode/geo?key={AMAP_KEY}&address={location}&city={city}"\n'
    "    r = requests.get(url, timeout=10)\n"
    "    result = r.json()\n"
    '    print(f"[高德] 地理编码结果: {str(result)[:260]}...")\n'
    '    if result.get("geocodes"):\n'
    '        return result["geocodes"][0]["location"]\n'
    '    return f"未找到{city}{location}的坐标"\n'
    "\n"
    "\n"
    "def search_nearby_pois(longitude, latitude, keyword):\n"
    '    url = f"https://restapi.amap.com/v3/place/around?key={AMAP_KEY}&keywords={keyword}&location={longitude},{latitude}"\n'
    "    r = requests.get(url, timeout=10)\n"
    "    result = r.json()\n"
    '    print(f"[高德] 搜索关键字返回: {str(result)[:260]}...")\n'
    '    pois = result.get("pois", [])\n'
    '    if "pois" in result and result["pois"]:\n'
    "        ans = \"\"\n"
    "        for i in range(min(len(result[\"pois\"]), 5)):\n"
    '            name = result["pois"][i]["name"]\n'
    '            address = result["pois"][i]["address"] or "地址未知"\n'
    '            distance = result["pois"][i]["distance"] or "未知"\n'
    '            ans += f"{name}({address})距离:{distance}米\\n"\n'
    "        return ans\n"
    "    return ans\n",
    "a-funcs",
))
cells.append(code(
    "def get_completion(messages):\n"
    "    completion = client.chat.completions.create(\n"
    '        model="deepseek-flash",\n'
    "        messages=messages,\n"
    "        tools=tools,\n"
    '        tool_choice="auto",\n'
    "    )\n"
    "    return completion.choices[0].message\n"
    "\n"
    "\n"
    'prompt = "我想在上海太古里附近喝咖啡，给我推荐几个"\n'
    "messages = [\n"
    '    {"role": "system", "content": "你是一个地图通，你可以找到任何地址。"},\n'
    '    {"role": "user", "content": prompt},\n'
    "]\n"
    "\n"
    "response = get_completion(messages)\n"
    'print("=====第一轮回复=====")\n'
    "print(response.content)\n"
    "print(\"请求的工具:\", [t.function.name for t in (response.tool_calls or [])])\n",
    "a-first",
))
cells.append(code(
    "# 手工执行工具调用，直到模型不再请求工具\n"
    "rounds = 0\n"
    "while response.tool_calls:\n"
    "    rounds += 1\n"
    "    messages.append(response)                      # 关键：把带 tool_calls 的 AIMessage 放回去\n"
    "    for tool_call in response.tool_calls:\n"
    '        args = json.loads(tool_call.function.arguments)\n'
    '        print(f"参数展开: {args}")\n'
    '        func_name = tool_call.function.name\n'
    '        if func_name == "get_location_coordinate":\n'
    '            result = get_location_coordinate(**args)\n'
    '        elif func_name == "search_nearby_pois":\n'
    '            result = search_nearby_pois(**args)\n'
    "        else:\n"
    '            result = f"未知工具: {func_name}"\n'
    '        print(f"工具结果: {str(result)[:260]}...")\n'
    "        messages.append({\n"
    '            "role": "tool",\n'
    '            "tool_call_id": tool_call.id,\n'
    '            "content": str(result),\n'
    "        })\n"
    "    response = get_completion(messages)\n"
    "    rounds += 1\n"
    "\n"
    "messages.append(response)   # 最终回答也留在历史里\n"
    "\n"
    'print(f"\\n共 {rounds} 次模型调用")\n'
    'print("=====最终回复=====")\n'
    "print(response.content)\n",
    "a-loop",
))

# ---------------- B ----------------
cells.append(md("## B. LangChain：`@tool` + `bind_tools`", "md-b"))
cells.append(code(
    "from langchain_openai import ChatOpenAI\n"
    "from langchain_core.tools import tool\n"
    "from langchain_core.messages import ToolMessage\n"
    "\n"
    "\n"
    "@tool\n"
    "def get_weather(city: str) -> str:\n"
    '    """获取某个城市的天气"""\n'
    '    return f"{city}今天晴，25°C"\n'
    "\n"
    "\n"
    "llm = ChatOpenAI(model=\"deepseek-flash\",\n"
    '                 api_key=os.getenv("DEEPSEEK_API_KEY"),\n'
    '                 base_url="https://api.deepseek.com")\n'
    "llm_with_tools = llm.bind_tools([get_weather])\n"
    "\n"
    'resp1 = llm_with_tools.invoke("北京天气怎么样?") \n'
    'print("resp1.content :", repr(resp1.content))\n'
    'print("需要工具:", resp1.tool_calls)\n',
    "b-first",
))
cells.append(code(
    'resp2 = llm_with_tools.invoke("你好")\n'
    'print("直接回答:", resp2.content)\n',
    "b-direct",
))
cells.append(code(
    'tools_by_name = {get_weather.name: get_weather}\n'
    "\n"
    'messages = [("human", "北京天气怎么样？"), resp1]\n'
    "for tc in resp1.tool_calls:\n"
    '    tool_output = tools_by_name[tc["name"]].invoke(tc["args"])\n'
    '    messages.append(ToolMessage(content=str(tool_output), tool_call_id=tc["id"]))\n'
    "\n"
    "final = llm_with_tools.invoke(messages)\n"
    "print(final.content)\n",
    "b-final",
))

# ---------------- C ----------------
cells.append(md("## C. `create_agent`：一行创建，自动跑工具循环", "md-c"))
cells.append(code(
    "from langchain.agents import create_agent\n"
    "\n"
    "agent = create_agent(\n"
    "    model=llm,\n"
    "    tools=[get_weather],\n"
    "    system_prompt='你是乐于助人的助手。',\n"
    ")\n"
    "\n"
    "result = agent.invoke(\n"
    '    {"messages": [{"role": "user", "content": "北京天气怎么样？"}]}\n'
    ")\n"
    "print(result['messages'][-1].content)\n",
    "c-agent",
))

# ---------------- D ----------------
cells.append(md("## D. `create_agent` + `temperature=0.5`", "md-d"))
cells.append(code(
    "llm_t = ChatOpenAI(model=\"deepseek-flash\",\n"
    '                   api_key=os.getenv("DEEPSEEK_API_KEY"),\n'
    '                   base_url="https://api.deepseek.com",\n'
    "                   temperature=0.5)\n"
    "\n"
    "agent_t = create_agent(\n"
    "    model=llm_t,\n"
    "    tools=[get_weather],\n"
    "    system_prompt='你是乐于助人的助手。',\n"
    ")\n"
    "\n"
    "result_t = agent_t.invoke(\n"
    '    {"messages": [{"role": "user", "content": "北京天气怎么样？"}]}\n'
    ")\n"
    "print(result_t['messages'][-1].content)\n",
    "d-temp",
))

# ---------------- E ----------------
cells.append(md(
    "## E. `create_agent` + `response_format`：Pydantic 结构化输出\n"
    "\n"
    "`response_format` 的实现方式是给模型动态加一个 `Answer` 伪工具并强制 `tool_choice`，\n"
    "而 DeepSeek 的推理模型不支持强制指定工具，所以要 `extra_body={\"thinking\": {\"type\": \"disabled\"}}` 关掉思考。\n",
    "md-e",
))
cells.append(code(
    "from pydantic import BaseModel\n"
    "\n"
    "\n"
    "@tool\n"
    "def search(query: str) -> str:\n"
    '    """搜索信息"""\n'
    '    return f"关于{query}的结果..."\n'
    "\n"
    "\n"
    "class Answer(BaseModel):\n"
    "    summary: str\n"
    "    confidence: float\n"
    "\n"
    "\n"
    "llm_nothink = ChatOpenAI(\n"
    '    model="deepseek-flash",\n'
    '    api_key=os.getenv("DEEPSEEK_API_KEY"),\n'
    '    base_url="https://api.deepseek.com",\n'
    '    extra_body={"thinking": {"type": "disabled"}},\n'
    ")\n"
    "\n"
    "agent_s = create_agent(\n"
    "    model=llm_nothink,\n"
    "    tools=[search],\n"
    "    system_prompt=('你是一个乐于助人的助手。'),\n"
    "    response_format=Answer,\n"
    ")\n"
    "\n"
    "result_s = agent_s.invoke(\n"
    '    {"messages": [{"role": "user", "content": "总结一下 AI 趋势"}]}\n'
    ")\n"
    "print('结果类型:', type(result_s).__name__)\n"
    "print('keys:', list(result_s.keys()))\n",
    "e-call",
))
cells.append(code(
    "print(result_s['structured_response'])\n"
    "print()\n"
    "print('summary   :', result_s['structured_response'].summary[:200], '...')\n"
    "print('confidence:', result_s['structured_response'].confidence)\n",
    "e-print",
))

# ---------------- F ----------------
cells.append(md("## F. `create_agent` + `InMemorySaver`：`thread_id` 多轮记忆", "md-f"))
cells.append(code(
    "from langgraph.checkpoint.memory import InMemorySaver\n"
    "\n"
    "agent_m = create_agent(\n"
    "    model=llm,\n"
    "    tools=[],\n"
    "    checkpointer=InMemorySaver(),\n"
    ")\n"
    "\n"
    'config = {"configurable": {"thread_id": "123"}}\n'
    "\n"
    "result1 = agent_m.invoke(\n"
    '    {"messages": [{"role": "user", "content": "我叫小明"}]},\n'
    "    config,\n"
    ")\n"
    "print('第一轮:', result1['messages'][-1].content)\n",
    "f-1",
))
cells.append(code(
    "result2 = agent_m.invoke(\n"
    '    {"messages": [{"role": "user", "content": "我叫什么？"}]},\n'
    "    config,\n"
    ")\n"
    "print('第二轮:', result2['messages'][-1].content)\n"
    "print('本轮上下文消息数:', len(result2['messages']))\n",
    "f-2",
))

nb = {
    "cells": cells,
    "metadata": {
        "kernelspec": {"display_name": "uv-demo (Python 3.12.16)", "language": "python", "name": "uv-demo"},
        "language_info": {"name": "python", "version": "3.12.16", "mimetype": "text/x-python",
                          "codemirror_mode": {"name": "ipython", "version": 3},
                          "pygments_lexer": "ipython3", "nbconvert_exporter": "python",
                          "file_extension": ".py"},
    },
    "nbformat": 4,
    "nbformat_minor": 5,
}

with open(OUT, "w", encoding="utf-8") as f:
    json.dump(nb, f, ensure_ascii=False, indent=1)
print("written", OUT, os.path.getsize(OUT), "bytes,", len(cells), "cells")
