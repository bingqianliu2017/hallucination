"""Runtime configuration from environment."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

load_dotenv()

ZHIPU_API_KEY: str = os.getenv("ZHIPU_API_KEY", "")
ZHIPU_BASE_URL: str = os.getenv(
    "ZHIPU_BASE_URL",
    "https://open.bigmodel.cn/api/paas/v4",
)
CHAT_MODEL: str = os.getenv("CHAT_MODEL", "glm-4-flash")

# OpenWeatherMap：https://openweathermap.org/api （Current Weather）
OPENWEATHER_API_KEY: str = os.getenv("OPENWEATHER_API_KEY", "")

# python_agent/ — 项目根为包含 app/、web/ 的目录
PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_CAREER_DIR = PROJECT_ROOT / "output" / "career_plans"
OUTPUT_CAREER_DIR.mkdir(parents=True, exist_ok=True)

_DEFAULT_SKILL_FALLBACK = ["career-planning"]


def load_default_skill_ids() -> list[str]:
    """与仓库根目录 config/development.yaml 中 skills.default 对齐；缺省为常用技能列表。"""
    p = PROJECT_ROOT / "config" / "development.yaml"
    if not p.is_file():
        return list(_DEFAULT_SKILL_FALLBACK)
    try:
        data: Any = yaml.safe_load(p.read_text(encoding="utf-8"))
    except Exception:
        return list(_DEFAULT_SKILL_FALLBACK)
    if not isinstance(data, dict):
        return list(_DEFAULT_SKILL_FALLBACK)
    skills = data.get("skills")
    if not isinstance(skills, dict):
        return list(_DEFAULT_SKILL_FALLBACK)
    defs = skills.get("default")
    if not isinstance(defs, list):
        return list(_DEFAULT_SKILL_FALLBACK)
    out = [str(x).strip() for x in defs if str(x).strip()]
    return out or list(_DEFAULT_SKILL_FALLBACK)
