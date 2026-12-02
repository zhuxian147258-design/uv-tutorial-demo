# uv 安装与多版本 Python 环境搭建记录

环境：Windows 11 (10.0.26200) + PowerShell 5.1　|　日期：2026-11-13（2026-11-23 增补 Chapter 5）

## 0. Notebook 索引

| 文件 | 内容 |
| --- | --- |
| `chat_first.ipynb` | 原生 OpenAI SDK 首轮对话，`AIMessage` 字段逐个拆 |
| `llm_demos.ipynb` | 六种典型场景（采样参数 / JSON / 多轮 / 模板 / system / 分类） |
| `langchain_basics.ipynb` | LangChain 调用 DeepSeek 的返回结构 |
| `langchain_chat_cost.ipynb` | 字段打印 + token 用量 + 计费 |
| `langchain_tools.ipynb` | 工具调用完整链路（`@tool` → `bind_tools` → `ToolMessage`） |
| `agent_tool_demos.ipynb` | 工具调用六种写法对照（含高德 POI、`response_format`、记忆） |
| `langchain_structured_output.ipynb` | **Chapter 5**：`response_format` 结构化输出（ToolStrategy / ProviderStrategy） |

## 1. 安装 uv

```powershell
irm https://astral.sh/uv/install.ps1 | iex
```

- 安装位置：`C:\Users\27096\.local\bin\uv.exe`（含 `uvx.exe`、`uvw.exe`）
- 安装器已把 `C:\Users\27096\.local\bin` 追加进**用户 PATH**（已持久化）
- 版本：`uv 0.13.8 (3d97a6aad 2026-11-12 x86_64-pc-windows-msvc)`

## 2. 环境变量（均已写入用户级注册表，永久生效）

| 变量 | 值 | 作用 |
| --- | --- | --- |
| `UV_DEFAULT_INDEX` | `https://pypi.tuna.tsinghua.edu.cn/simple` | 默认源改为清华镜像（pypi.org 的 IPv6 CDN 在本机几乎不可用，直连会卡死） |
| `UV_CACHE_DIR` | `C:\Users\27096\.local\share\uv\cache` | 包缓存目录 |
| `UV_PYTHON_INSTALL_DIR` | `C:\Users\27096\.local\share\uv\python` | uv 托管的 Python 安装目录 |
| `UV_TOOL_DIR` | `C:\Users\27096\.local\share\uv\tools` | uv tool 安装目录 |
| `UV_LINK_MODE` | `copy` | 跨盘时不使用硬链接，避免报错 |
| `UV_HTTP_TIMEOUT` | `120` | 宽松超时，弱网更稳 |

写入方式：

```powershell
[Environment]::SetEnvironmentVariable('UV_DEFAULT_INDEX','https://pypi.tuna.tsinghua.edu.cn/simple','User')
```

> 已经打开的终端/进程不会自动继承新变量，需新开一个终端（或重启宿主进程）。

截图：`uv-env-vars.png`

## 3. 安装 Python 3.11 / 3.12 / 3.13

```powershell
uv python install 3.11 3.12 3.13
```

| 版本 | 实际路径 |
| --- | --- |
| 3.11.18 | `~\.local\share\uv\python\cpython-3.11-windows-x86_64-none\python.exe` |
| 3.12.16 | `~\.local\share\uv\python\cpython-3.12-windows-x86_64-none\python.exe` |
| 3.13.18 | `~\.local\share\uv\python\cpython-3.13-windows-x86_64-none\python.exe` |

同时在 `~\.local\bin` 生成了 `python3.11.exe` / `python3.12.exe` / `python3.13.exe` 三个可执行入口。

## 4. 空目录 + uv sync 同步依赖

```powershell
mkdir 'C:\deep seek\uv-demo'
cd 'C:\deep seek\uv-demo'
# 放入 pyproject.toml（name=lc, requires-python>=3.12）
uv sync --python 3.12
```

结果：

- 解析 **109** 个包，安装 **104** 个包，全流程约 45 秒（清华镜像）
- 生成 `.venv`（CPython 3.12.16）与 `uv.lock`
- `uv tree --depth 1` 顶层依赖：deepagents 0.7.37 / faiss-cpu 1.16.0 / ipykernel 7.4.0 /
  langchain 1.5.0 / langchain-community 0.4.2 / langchain-openai 1.7.4 /
  langchain-text-splitters 1.1.3 / python-dotenv 1.2.4 / rank-bm25 0.2.2
- 完整依赖树见 `uv-tree.txt`（210 行），截图见 `uv-sync-tree.png`

## 踩坑记录

1. `uv sync` 首次卡住十几分钟：本机解析 `files.pythonhosted.org` 走 IPv6（Fastly）几乎 0 速率。
   把 `UV_DEFAULT_INDEX` 指向清华镜像后，同样的下载量 19 秒完成。
2. Windows PowerShell 5.1 读取 `.ps1` 默认按 ANSI 解码，含中文的脚本必须存成 **UTF-8 with BOM**，否则中文被拆坏直接语法报错。
3. 用 `Start-Process` 启动控制台窗口时窗口不可见（`MainWindowHandle=0`），改用 `cmd /c start "" powershell ...` 才拿到可见窗口并完成截图。

## 5. 首次对话（DeepSeek API）

```powershell
[Environment]::SetEnvironmentVariable('DEEPSEEK_API_KEY','sk-...','User')   # 永久用户变量
$env:DEEPSEEK_API_KEY = [Environment]::GetEnvironmentVariable('DEEPSEEK_API_KEY','User')
cd 'C:\deep seek\uv-demo'
.\.venv\Scripts\python.exe chat_first.py
```

脚本用 `langchain_openai.ChatOpenAI(base_url="https://api.deepseek.com", model="deepseek-flash")`，
逐一打印 `AIMessage` 的全部字段（type / id / content / additional_kwargs / response_metadata /
usage_metadata / tool_calls ...），并按输入 0.8 元、输出 2.7 元每百万 tokens 计费。

最近一次运行：输入 43 tokens、输出 105 tokens（其中 reasoning 88），合计 **0.00031790 元**。
完整结果：`out/chat_first_result.json`。

> 注意：`completion_tokens` 已包含 `reasoning_tokens`，计费时按整个 completion_tokens 乘输出单价即可，不要重复计算。

## 6. Notebook 版本（chat_first.ipynb）

`chat_first.ipynb` 用原生 `openai` SDK（OpenAI 兼容协议）分单元格展示，输出已固化在文件里，
打开即可看到效果；点「全部运行」可重跑。截图见 `notebook_preview.png`。

单元格顺序：import → 建 client → 发请求 → `model_dump_json()` → `id` → `choices` →
`message.content` → `usage` → 取 token 数并计费。

```python
completion_tokens = completion.usage.completion_tokens
prompt_tokens = completion.usage.prompt_tokens
total_tokens = completion.usage.total_tokens

input_cost = prompt_tokens/1000000*0.8
print_cost = completion_tokens/1000000*2.7

print(f"本次调用消耗token数量为: {total_tokens}, 其中耗费输入消耗: {input_cost:.10f}元, 输出消耗: {print_cost:.10f}元")
```

已注册 Jupyter 内核 `uv-demo (Python 3.12.16)` → `%APPDATA%\jupyter\kernels\uv-demo\kernel.json`，
指向项目 `.venv`，在 VS Code / Jupyter 里选该内核即可运行。

## 7. 六种典型场景（llm_demos.ipynb）

20 个单元格、13 个 code cell，全部用 `deepseek-flash` 真实跑过，输出已固化：

| # | 场景 | 关键点 |
| --- | --- | --- |
| 1 | 采样参数 | `temperature` 0.7 / 1.9、`presence_penalty=-2`、`extra_body={"repetition_penalty":1.5}` |
| 2 | 结构化 JSON | prompt 约束格式 + `json.loads` 反序列化 |
| 3 | 多轮对话 | `messages` 里回填 assistant 历史，API 本身无状态 |
| 4 | 模板 + 批量 | `prompt_template.format(...)` 循环处理多条评论 |
| 5 | System Prompt | 目标读者 / 结构 / 语气 / 注意项写进 system，产出长文 |
| 6 | 文本分类 | 封闭类别拼进 prompt；打印 `reasoning_content` 看判断过程 |

`deepseek-flash` 是推理模型，返回里带思维链，因此第 1 节的采样参数对最终文本影响会被稀释——
这是模型特性，不是参数写错。

## 8. 天气查询：地名 → adcode → 天气（多工具）

`weather_agent.py` 用 LangChain `@tool` 定义两个工具，靠 `bind_tools` 让模型自己决定调用顺序：

| 工具 | 高德接口 | 作用 |
| --- | --- | --- |
| `get_adcode(location)` | `/v3/config/district` | 地名 → `adcode` / `citycode` / 中心点 |
| `get_weather(adcode, extension)` | `/v3/weather/weatherInfo` | `base` 实况，`all` 三天预报 |

需要环境变量 `AMAP_KEY`（高德开放平台「Web服务」类型 Key）。

```powershell
# 无 Key 时先跑链路验证（工具响应打桩）
python test_weather_mock.py

# 有 Key 后真实请求
$env:AMAP_KEY = '你的Key'
python weather_agent.py "杭州明天天气怎么样？"
```

实测（打桩）三种问法：

| 提问 | 模型行为 |
| --- | --- |
| 杭州现在天气 | 2 轮串行：`get_adcode` → `get_weather(base)` |
| 上海未来三天 | 2 轮串行：`get_adcode` → `get_weather(all)` |
| 北京和杭州今天天气 | 第 1 轮并行 2 个 `get_adcode`，第 2 轮并行查天气 |

要点：`run()` 是循环而不是单次 invoke——模型可能先生成 adcode，再拿结果去查天气，
一轮对话里还可能并行发多个 tool_call；工具异常也包成 `{"ok": false, "error": ...}`
回填，让模型自己决定怎么说，而不是直接抛栈。

## 9. Chapter 5 · 结构化输出（response_format）

`langchain_structured_output.ipynb`，18 个 code cell，全部用 `deepseek-flash` 真跑，输出已固化。
核心只有一句：`result["structured_response"]` 拿到的就是传进去的 Pydantic 实例。

| 节 | 内容 | 实测结论 |
| --- | --- | --- |
| 0 | 依赖与模型 | 本章必须 `extra_body={"thinking": {"type": "disabled"}}` |
| 1 | `ContactInfo` 最小例子 | 轨迹是 `human → ai(tool_call) → tool`，`args` 即字段 |
| 2 | `ProductReview` 约束 schema | `ge/le`→`minimum/maximum`，`Literal`→`enum`，`description` 进工具 schema |
| 3 | `handle_errors` 五种取值 | `True` 回填错误重试（轨迹里两条 ToolMessage）、`False` 抛 `StructuredOutputValidationError` |
| 4 | `model_dump()` / `model_dump_json()` | 落库 `out/chapter5_review.json` |
| 5 | 批量 | 3 条评论一次 agent、2.3s，写 `out/chapter5_batch.json` |
| 6 | `ProviderStrategy` | DeepSeek 直接 400，见坑 2 |
| 7 | 两条路线开销 | 都是单次工具调用，token 基本一致（约 387 入 / 74 出） |

三个实测坑：

1. **思考模式拒绝强制 `tool_choice`**：`deepseek-flash` 开思考时 `ToolStrategy` 直接回
   `400 Thinking mode does not support this tool_choice`。解法：`extra_body={"thinking": {"type": "disabled"}}`，
   或换 `deepseek-chat`（非思考模型）。
2. **DeepSeek 没有 `json_schema` 能力**：`ProviderStrategy(strict=True)` 和
   `with_structured_output(method="json_schema")` 都回 `400 This response_format type is unavailable now`；
   能用的只有工具调用路线（`ToolStrategy` / `with_structured_output(method="function_calling")`）。
   `method="json_mode"` 还额外要求 prompt 里出现 "json" 字样。
3. **`handle_errors=True` 不是免费的**：校验失败会多一轮 LLM 调用。生产环境建议
   `True` + 外层 `except StructuredOutputValidationError` 双保险。

生成脚本 `_capture/make_nb7.py`（改内容后重跑即可重建并执行整份 notebook）；HTML 预览
`langchain_structured_output.html`。




