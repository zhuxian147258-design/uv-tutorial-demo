"""天气查询（免 Key 版）：地名 → 经纬度 → Open-Meteo 天气预报。

和 weather_agent.py 完全相同的架构（两个工具 + 多轮循环 + 并行 tool_calls），
只是把高德两个接口换成了 Open-Meteo 的免鉴权公开接口，用于在拿到高德 Key 之前先跑真实数据。

工具一  geocode(city)                 : Open-Meteo Geocoding，地名 → 经纬度
工具二  get_forecast(lat, lon, days)  : Open-Meteo Forecast，实况 + 逐日预报
"""

import json
import os
import sys

import requests
from langchain_core.messages import HumanMessage, ToolMessage
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI

GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
TIMEOUT = 20

# WMO 天气代码 → 中文
WMO = {
    0: "晴", 1: "晴间多云", 2: "多云", 3: "阴",
    45: "雾", 48: "冻雾",
    51: "小毛毛雨", 53: "毛毛雨", 55: "大毛毛雨",
    56: "冻毛毛雨", 57: "强冻毛毛雨",
    61: "小雨", 63: "中雨", 65: "大雨",
    66: "冻雨", 67: "强冻雨",
    71: "小雪", 73: "中雪", 75: "大雪", 77: "雪粒",
    80: "阵雨", 81: "强阵雨", 82: "暴雨",
    85: "阵雪", 86: "强阵雪",
    95: "雷阵雨", 96: "雷阵雨伴冰雹", 99: "强雷暴伴冰雹",
}


def _get(url: str, params: dict) -> dict:
    r = requests.get(url, params=params, timeout=TIMEOUT)
    r.raise_for_status()
    return r.json()


@tool
def geocode(city: str) -> str:
    """把城市名（如"杭州""Shanghai"）转换成经纬度坐标。

    查天气前如果只有地名，必须先调用本工具拿到 latitude / longitude。
    返回 JSON：name / latitude / longitude / timezone / country。
    """
    data = _get(GEOCODE_URL, {"name": city, "count": 1, "language": "zh", "format": "json"})
    results = data.get("results") or []
    if not results:
        return json.dumps({"ok": False, "error": f"未找到地名：{city}"}, ensure_ascii=False)
    r = results[0]
    return json.dumps(
        {
            "ok": True,
            "query": city,
            "name": r.get("name"),
            "admin1": r.get("admin1"),
            "country": r.get("country"),
            "latitude": r.get("latitude"),
            "longitude": r.get("longitude"),
            "timezone": r.get("timezone"),
        },
        ensure_ascii=False,
    )


@tool
def get_forecast(latitude: float, longitude: float, days: int = 1) -> str:
    """按经纬度查询天气：返回当前实况 + 未来 days 天（1~7）的逐日预报。

    latitude / longitude 由 geocode 工具给出。
    """
    days = max(1, min(int(days), 7))
    data = _get(
        FORECAST_URL,
        {
            "latitude": latitude,
            "longitude": longitude,
            "current": "temperature_2m,relative_humidity_2m,apparent_temperature,weather_code,wind_speed_10m",
            "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max",
            "timezone": "Asia/Shanghai",
            "forecast_days": days,
        },
    )

    cur = data.get("current") or {}
    daily = data.get("daily") or {}
    dates = daily.get("time") or []

    forecast = []
    for i, d in enumerate(dates):
        code = (daily.get("weather_code") or [None] * (i + 1))[i]
        forecast.append(
            {
                "日期": d,
                "天气": WMO.get(code, f"code={code}"),
                "最高": f"{(daily.get('temperature_2m_max') or [None])[i]}℃",
                "最低": f"{(daily.get('temperature_2m_min') or [None])[i]}℃",
                "降水概率": f"{(daily.get('precipitation_probability_max') or [None])[i]}%",
            }
        )

    return json.dumps(
        {
            "ok": True,
            "坐标": f"{data.get('latitude')},{data.get('longitude')}",
            "当前实况": {
                "气温": f"{cur.get('temperature_2m')}℃",
                "体感": f"{cur.get('apparent_temperature')}℃",
                "湿度": f"{cur.get('relative_humidity_2m')}%",
                "风速": f"{cur.get('wind_speed_10m')} km/h",
                "天气": WMO.get(cur.get("weather_code"), f"code={cur.get('weather_code')}"),
                "时刻": cur.get("time"),
            },
            "逐日预报": forecast,
        },
        ensure_ascii=False,
    )


TOOLS = {geocode.name: geocode, get_forecast.name: get_forecast}


def build_llm():
    return ChatOpenAI(
        model="deepseek-flash",
        api_key=os.getenv("DEEPSEEK_API_KEY"),
        base_url="https://api.deepseek.com",
        temperature=0,
    ).bind_tools([geocode, get_forecast])


def run(question: str, llm=None, max_rounds: int = 6, verbose: bool = True):
    llm = llm or build_llm()
    messages = [HumanMessage(question)]
    if verbose:
        print(f"用户提问: {question}\n")

    for rnd in range(1, max_rounds + 1):
        resp = llm.invoke(messages)
        messages.append(resp)

        if not resp.tool_calls:
            if verbose:
                print(f"--- 第 {rnd} 轮：最终回答 ---")
                print(resp.content)
            return resp, messages

        if verbose:
            print(f"--- 第 {rnd} 轮：请求调用 {len(resp.tool_calls)} 个工具 ---")
        for tc in resp.tool_calls:
            if verbose:
                print(f"  → {tc['name']}({json.dumps(tc['args'], ensure_ascii=False)})")
            try:
                out = TOOLS[tc["name"]].invoke(tc["args"])
            except Exception as e:
                out = json.dumps({"ok": False, "error": f"{type(e).__name__}: {e}"}, ensure_ascii=False)
            if verbose:
                print(f"    ← {out}")
            messages.append(ToolMessage(content=str(out), tool_call_id=tc["id"]))
        if verbose:
            print()

    raise RuntimeError(f"超过 {max_rounds} 轮仍未得到最终回答")


if __name__ == "__main__":
    q = sys.argv[1] if len(sys.argv) > 1 else "杭州现在天气怎么样？"
    run(q)
