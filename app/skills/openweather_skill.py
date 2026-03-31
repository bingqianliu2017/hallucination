"""
OpenWeatherMap Current Weather API（/data/2.5/weather）——实时天气，非预报时段名称中的 2.5 指 API 版本。
"""

from __future__ import annotations

import json
from typing import Any

import httpx

from app.config import OPENWEATHER_API_KEY

OWM_WEATHER_URL = "https://api.openweathermap.org/data/2.5/weather"

# 常用「中文 / 带市后缀」→ OpenWeather 英文市名（可再自动加 ,CN）
_CN_CITY_EN: dict[str, str] = {
    "北京": "Beijing",
    "北京市": "Beijing",
    "上海": "Shanghai",
    "上海市": "Shanghai",
    "天津": "Tianjin",
    "天津市": "Tianjin",
    "重庆": "Chongqing",
    "重庆市": "Chongqing",
    "广州": "Guangzhou",
    "广州市": "Guangzhou",
    "深圳市": "Shenzhen",
    "深圳": "Shenzhen",
    "杭州": "Hangzhou",
    "南京": "Nanjing",
    "成都": "Chengdu",
    "武汉": "Wuhan",
    "西安": "Xian",
    "西安市": "Xian",
    "苏州": "Suzhou",
    "郑州": "Zhengzhou",
    "长沙": "Changsha",
    "东莞": "Dongguan",
    "青岛": "Qingdao",
    "沈阳": "Shenyang",
    "宁波": "Ningbo",
    "昆明": "Kunming",
    "大连": "Dalian",
    "厦门": "Xiamen",
    "合肥": "Hefei",
    "福州": "Fuzhou",
    "哈尔滨": "Harbin",
    "济南": "Jinan",
    "石家庄": "Shijiazhuang",
    "长春": "Changchun",
    "温州": "Wenzhou",
    "贵阳": "Guiyang",
    "南宁": "Nanning",
    "金华": "Jinhua",
    "常州": "Changzhou",
    "珠海": "Zhuhai",
    "惠州": "Huizhou",
    "嘉兴": "Jiaxing",
    "南通": "Nantong",
    "保定": "Baoding",
    "兰州": "Lanzhou",
    "台州": "Taizhou",
    "徐州": "Xuzhou",
    "太原": "Taiyuan",
    "绍兴": "Shaoxing",
    "烟台": "Yantai",
    "海口": "Haikou",
    "乌鲁木齐": "Urumqi",
    "呼和浩特": "Hohhot",
    "银川": "Yinchuan",
    "西宁": "Xining",
    "拉萨": "Lhasa",
    "香港": "Hong Kong",
    "澳门": "Macau",
    "台北": "Taipei",
    "廊坊": "Langfang",
    "唐山": "Tangshan",
    "秦皇岛": "Qinhuangdao",
    "邯郸": "Handan",
    "邢台": "Xingtai",
}


def _has_cjk(s: str) -> bool:
    return any("\u4e00" <= c <= "\u9fff" for c in s)


def _normalize_query(loc: str) -> str:
    """
    将用户/模型传入的 loc 转为 OpenWeather 更适合的 q。
    - 已含英文或 lat,lon 等则基本保持原样
    - 命中中文映射表 → City,CN
    - 未映射但含中文 → 原串 + ,CN（部分城市 API 可识别）
    """
    s = loc.strip()
    if not s:
        return s
    low = s.lower()
    if s in _CN_CITY_EN:
        return f"{_CN_CITY_EN[s]},CN"
    if s.endswith("市") and s[:-1] in _CN_CITY_EN:
        return f"{_CN_CITY_EN[s[:-1]]},CN"
    if _has_cjk(s):
        if not low.endswith(",cn") and ",cn" not in low:
            return f"{s},CN"
    return s


def get_weather_impl(loc: str, timeout: float = 20.0) -> str:
    """
    按城市名查询当前天气，返回供模型使用的多行文本（含结构化要点）。
    loc：城市名；可直接传中文常见市名（如 北京、廊坊），服务端会映射或加 ,CN 再请求 API；也可传 Beijing、Shanghai,CN 等。
    """
    city = (loc or "").strip()
    if not city:
        return json.dumps({"error": "缺少参数 loc"}, ensure_ascii=False)

    key = (OPENWEATHER_API_KEY or "").strip()
    if not key:
        return json.dumps(
            {
                "error": "未配置 OPENWEATHER_API_KEY",
                "hint": "在 .env 中设置 OPENWEATHER_API_KEY（https://openweathermap.org/api）",
            },
            ensure_ascii=False,
        )

    q = _normalize_query(city)

    params: dict[str, str] = {
        "q": q,
        "appid": key,
        "units": "metric",
        "lang": "zh_cn",
    }

    try:
        with httpx.Client(timeout=timeout) as client:
            r = client.get(OWM_WEATHER_URL, params=params)
    except httpx.HTTPError as e:
        return json.dumps({"error": f"请求失败: {e}"}, ensure_ascii=False)

    try:
        data: dict[str, Any] = r.json()
    except json.JSONDecodeError:
        return json.dumps(
            {"error": "响应非 JSON", "http_status": r.status_code},
            ensure_ascii=False,
        )

    if r.status_code != 200:
        msg = data.get("message", data.get("cod", "unknown"))
        return json.dumps(
            {
                "error": f"OpenWeather 错误：{msg}",
                "hint": "请检查 OPENWEATHER_API_KEY 是否有效；市名可试英文（Beijing）或「城市,CN」；小城市可能需更精确拼写",
                "tried_query": q,
            },
            ensure_ascii=False,
        )

    lines: list[str] = []
    name = data.get("name", city)
    if q != city:
        lines.append(f"查询参数：{city} → API q={q}")
    country = (data.get("sys") or {}).get("country", "")
    if country:
        lines.append(f"地点：{name}（{country}）")
    else:
        lines.append(f"地点：{name}")

    weather_list = data.get("weather") or []
    if weather_list and isinstance(weather_list, list):
        w0 = weather_list[0]
        desc = w0.get("description", "")
        main_w = w0.get("main", "")
        if main_w or desc:
            lines.append(f"天气状况：{desc}" + (f"（{main_w}）" if main_w else ""))

    main = data.get("main") or {}
    if "temp" in main:
        lines.append(f"当前温度：{main.get('temp')}°C")
    if main.get("feels_like") is not None:
        lines.append(f"体感温度：{main['feels_like']}°C")
    if main.get("humidity") is not None:
        lines.append(f"湿度：{main['humidity']}%")
    if main.get("pressure") is not None:
        lines.append(f"气压：{main['pressure']} hPa")

    wind = data.get("wind") or {}
    if wind:
        spd = wind.get("speed")
        deg = wind.get("deg")
        wparts = []
        if spd is not None:
            wparts.append(f"{spd} m/s")
        if deg is not None:
            wparts.append(f"风向 {deg}°")
        if wparts:
            lines.append("风：" + "，".join(wparts))

    clouds = data.get("clouds") or {}
    if isinstance(clouds, dict) and clouds.get("all") is not None:
        lines.append(f"云量：{clouds['all']}%")

    vis = data.get("visibility")
    if vis is not None:
        lines.append(f"能见度：约 {int(vis) / 1000:.1f} km")

    lines.append("数据来源：OpenWeatherMap Current Weather API（实时观测/就近格点）")

    return "\n".join(lines)
