"""天气查询：地名 → adcode → 高德天气，两步工具调用（LangChain Function Calling）。

工具一  get_adcode(location)  : 高德行政区划查询，把"杭州"转成 adcode=330100
工具二  get_weather(adcode)   : 高德天气查询，支持实况(base)与预报(all)

依赖环境变量 AMAP_KEY（高德「Web服务」类型 Key）。
"""

import json
import os
import sys

import requests
from langchain_core.messages import HumanMessage, ToolMessage
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI

AMAP_GEO = "https://restapi.amap.com/v3/config/district"
AMAP_WEATHER = "https://restapi.amap.com/v3/weather/weatherInfo"
TIMEOUT = 10


def _get(url: str, params: dict) -> dict:
    """统一的 HTTP 入口，方便测试时打桩。"""
    resp = requests.get(url, params=params, timeout=TIMEOUT)
    resp.raise_for_status()
    return resp.json()


def _amap_key() -> str:
    key = os.getenv("AMAP_KEY")
    if not key:
        raise RuntimeError("缺少环境变量 AMAP_KEY（高德 Web服务 Key）")
    return key


@tool
def get_adcode(location: str) -> str:
    """把地名（如"杭州""北京市朝阳区"）转换成高德行政区划代码 adcode。

    返回 JSON 字符串，包含 name / adcode / level / citycode。
    查天气前如果只有地名，必须先调用本工具拿到 adcode。
    """
    data = _get(
        AMAP_GEO,
        {"keywords": location, "subdistrict": 0, "extensions": "base", "key": _amap_key()},
    )
    if str(data.get("status")) != "1":
        return json.dumps(
            {"ok": False, "error": data.get("info"), "infocode": data.get("infocode")},
            ensure_ascii=False,
        )

    districts = data.get("districts") or []
    if not districts:
        return json.dumps({"ok": False, "error": f"未找到地名：{location}"}, ensure_ascii=False)

    d = districts[0]
    return json.dumps(
        {
            "ok": True,
            "query": location,
            "name": d.get("name"),
            "adcode": d.get("adcode"),
            "level": d.get("level"),
            "citycode": d.get("citycode"),
            "center": d.get("center"),
        },
        ensure_ascii=False,
    )


@tool
def get_weather(adcode: str, extension: str = "base") -> str:
    """根据 adcode 查询高德天气。

    adcode: 6 位行政区划代码，如 330100（由 get_adcode 得到）
    extension: "base" 查当前实况，"all" 查今明后三天预报
    返回 JSON 字符串：实况含 weather/temperature/wind/humidity，预报含 casts 数组。
    """
    ext = "all" if str(extension).lower() in ("all", "forecast", "3d") else "base"
    data = _get(
        AMAP_WEATHER,
        {"city": adcode, "extensions": ext, "key": _amap_key()},
    )
    if str(data.get("status")) != "1":
        return json.dumps(
            {"ok": False, "error": data.get("info"), "infocode": data.get("infocode")},
            ensure_ascii=False,
        )

    if ext == "base":
        lives = data.get("lives") or []
        if not lives:
            return json.dumps({"ok": False, "error": "该地区暂无实况数据"}, ensure_ascii=False)
        x = lives[0]
        return json.dumps(
            {
                "ok": True,
                "类型": "实况",
                "省份": x.get("province"),
                "城市": x.get("city"),
                "天气": x.get("weather"),
                "气温": f"{x.get('temperature')}℃",
                "风向": x.get("winddirection"),
                "风力": f"{x.get('windpower')}级",
                "湿度": f"{x.get('humidity')}%",
                "发布时间": x.get("reporttime"),
            },
            ensure_ascii=False,
        )

    forecasts = data.get("forecasts") or []
    if not forecasts:
        return json.dumps({"ok": False, "error": "该地区暂无预报数据"}, ensure_ascii=False)
    f = forecasts[0]
    casts = [
        {
            "日期": c.get("date"),
            "星期": c.get("week"),
            "白天": c.get("dayweather"),
            "夜间": c.get("nightweather"),
            "气温": f"{c.get('nighttemp')}~{c.get('daytemp')}℃",
            "风向": f"{c.get('daywind')}风{c.get('daypower')}级",
        }
        for c in (f.get("casts") or [])
    ]
    return json.dumps(
        {"ok": True, "类型": "预报", "省份": f.get("province"), "城市": f.get("city"), "预报": casts},
        ensure_ascii=False,
    )


TOOLS = {get_adcode.name: get_adcode, get_weather.name: get_weather}


def build_llm():
    return ChatOpenAI(
        model="deepseek-flash",
        api_key=os.getenv("DEEPSEEK_API_KEY"),
        base_url="https://api.deepseek.com",
        temperature=0,
    ).bind_tools([get_adcode, get_weather])


def run(question: str, llm=None, max_rounds: int = 6, verbose: bool = True):
    """多工具循环：模型可能连续调用（地名→adcode→天气），也可能并行调用多个城市。"""
    llm = llm or build_llm()
    messages = [HumanMessage(question)]
    if verbose:
        print(f"用户提问: {question}\n")

    for rnd in range(1, max_rounds + 1):
        resp = llm.invoke(messages)
        messages.append(resp)

        if not resp.tool_calls:
            if verbose:
                print(f"--- 第 {rnd} 轮：模型给出最终回答 ---")
                print(resp.content)
            return resp, messages

        if verbose:
            print(f"--- 第 {rnd} 轮：模型请求调用 {len(resp.tool_calls)} 个工具 ---")
        for tc in resp.tool_calls:
            args = tc["args"]
            if verbose:
                print(f"  → {tc['name']}({json.dumps(args, ensure_ascii=False)})  id={tc['id']}")
            try:
                out = TOOLS[tc["name"]].invoke(args)
            except Exception as e:  # 工具异常也要回填，模型才知道失败了
                out = json.dumps({"ok": False, "error": f"{type(e).__name__}: {e}"}, ensure_ascii=False)
            if verbose:
                print(f"    ← {out}")
            messages.append(ToolMessage(content=str(out), tool_call_id=tc["id"]))
        if verbose:
            print()

    raise RuntimeError(f"超过 {max_rounds} 轮仍未得到最终回答")


if __name__ == "__main__":
    q = sys.argv[1] if len(sys.argv) > 1 else "杭州今天天气怎么样？"
    run(q)
