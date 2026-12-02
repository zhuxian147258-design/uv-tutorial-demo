"""用打桩的高德响应验证「多工具链路」，不需要真实 AMAP_KEY。

跑通后把 AMAP_KEY 换成真实 Key，删掉 patch_get 即可直连。
"""

import json
import os

import weather_agent as wa

os.environ.setdefault("AMAP_KEY", "mock-key")

CITY_DB = {
    "杭州": {"name": "杭州市", "adcode": "330100", "level": "city", "citycode": "0571", "center": "120.209947,30.245853"},
    "北京": {"name": "北京市", "adcode": "110000", "level": "province", "citycode": "010", "center": "116.407387,39.904179"},
    "上海": {"name": "上海市", "adcode": "310000", "level": "province", "citycode": "021", "center": "121.472644,31.231706"},
}
ADCODE_DB = {v["adcode"]: v["name"] for v in CITY_DB.values()}


def fake_get(url, params):
    """模拟高德两个接口的返回。"""
    if url == wa.AMAP_GEO:
        kw = params["keywords"]
        if kw in CITY_DB:
            return {"status": "1", "info": "OK", "infocode": "10000",
                    "count": "1", "districts": [CITY_DB[kw]]}
        if kw in ADCODE_DB:
            v = next(v for v in CITY_DB.values() if v["adcode"] == kw)
            return {"status": "1", "info": "OK", "infocode": "10000", "count": "1", "districts": [v]}
        return {"status": "1", "info": "OK", "infocode": "10000", "count": "0", "districts": []}

    if url == wa.AMAP_WEATHER:
        adcode = str(params["city"])
        city = ADCODE_DB.get(adcode)
        if not city:
            return {"status": "0", "info": "INVALID_PARAMS", "infocode": "20000"}
        if params.get("extensions") == "all":
            return {
                "status": "1", "info": "OK", "infocode": "10000", "count": "1",
                "forecasts": [{
                    "province": city, "city": city, "adcode": adcode, "reporttime": "2026-11-19 20:00:00",
                    "casts": [
                        {"date": "2026-11-19", "week": "4", "dayweather": "晴", "nightweather": "多云",
                         "daytemp": "21", "nighttemp": "12", "daywind": "西北", "daypower": "2"},
                        {"date": "2026-11-20", "week": "5", "dayweather": "多云", "nightweather": "阴",
                         "daytemp": "19", "nighttemp": "11", "daywind": "东", "daypower": "3"},
                        {"date": "2026-11-21", "week": "6", "dayweather": "小雨", "nightweather": "小雨",
                         "daytemp": "16", "nighttemp": "10", "daywind": "东北", "daypower": "3"},
                    ],
                }],
            }
        return {
            "status": "1", "info": "OK", "infocode": "10000", "count": "1",
            "lives": [{
                "province": city, "city": city, "adcode": adcode,
                "weather": "晴", "temperature": "21", "winddirection": "西北",
                "windpower": "2", "humidity": "48", "reporttime": "2026-11-19 20:00:00",
            }],
        }
    raise AssertionError(f"未知 URL: {url}")


wa._get = fake_get

if __name__ == "__main__":
    cases = [
        "杭州现在天气怎么样？",
        "上海未来三天天气如何？",
        "北京和杭州今天天气分别怎么样？",
    ]
    for q in cases:
        print("=" * 70)
        resp, msgs = wa.run(q)
        tools_used = [m.name for m in msgs if m.type == "tool" for m in [m]]
        print(f"消息条数: {len(msgs)}  工具消息: {len(tools_used)}")
        print()
