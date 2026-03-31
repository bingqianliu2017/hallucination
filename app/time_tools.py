"""服务端当前时间（供 get_time 工具）。"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone as dt_timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

_FALLBACK_SHANGHAI = dt_timezone(timedelta(hours=8))
_UTC = dt_timezone.utc


def _resolve_tz(name: str):
    u = name.upper()
    if u in ("UTC", "GMT"):
        return _UTC, "UTC"
    try:
        return ZoneInfo(name), name
    except ZoneInfoNotFoundError:
        if not name or name in ("Asia/Shanghai", "CST", "China"):
            return _FALLBACK_SHANGHAI, "Asia/Shanghai(UTC+8)"
        return _FALLBACK_SHANGHAI, f"Asia/Shanghai(UTC+8,fallback;requested {name!r} unavailable)"


def get_time_impl(timezone: str = "") -> str:
    """返回 JSON 字符串，供模型引用。"""
    name = (timezone or "").strip() or "Asia/Shanghai"
    tz, label = _resolve_tz(name)
    now = datetime.now(tz)
    weekday_zh = "星期" + "一二三四五六日"[now.weekday()]
    return json.dumps(
        {
            "timezone": label,
            "iso": now.isoformat(timespec="seconds"),
            "date": now.strftime("%Y-%m-%d"),
            "time": now.strftime("%H:%M:%S"),
            "weekday_zh": weekday_zh,
        },
        ensure_ascii=False,
    )
