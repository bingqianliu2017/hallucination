"""OpenAI / 智谱 compatible function tool JSON schemas."""

TOOL_DEFINITIONS: list[dict] = [
    {
        "type": "function",
        "function": {
            "name": "read_skill",
            "description": (
                "按需读取指定知识库（Skill）的完整 Markdown 内容（含 frontmatter 与正文）。"
                "当用户问题涉及职业规划等需要流程、边界或示例时调用。"
                "参数 skill_id 与系统提示「可用知识库」中的 ID 一致（如 career-planning）。"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "skill_id": {
                        "type": "string",
                        "description": "知识库 ID，与「可用知识库」列表中的反引号 ID 完全一致。",
                    },
                },
                "required": ["skill_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_time",
            "description": (
                "获取服务端当前日期与时间（指定 IANA 时区）。用户问「现在几点」「今天是星期几」「今天/本周」等与精确时间相关时调用；"
                "与 system 中的时间锚点不一致时可再调用校验。"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "timezone": {
                        "type": "string",
                        "description": "IANA 时区，如 Asia/Shanghai、UTC；可留空，默认为 Asia/Shanghai。",
                    },
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_weather",
            "description": (
                "查询即时天气：根据城市名称从 OpenWeatherMap 获取当前天气。"
                "loc 可传中文常用市名（如 北京、廊坊）或英文（Beijing）；服务端会做映射/补全 ,CN。"
                "换城市须重新调用并传入新的 loc。"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "loc": {
                        "type": "string",
                        "description": (
                            "城市名：中文或英文均可（例：北京、Beijing、上海,CN）。小号或县级市若失败可试拼音+英文上级市。"
                        ),
                    },
                },
                "required": ["loc"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_career_plan_document",
            "description": (
                "在已通过对话确认用户「兴趣、技能、职业目标」三项信息均具体可用后调用，"
                "生成职业规划 Word 文档（.docx）供用户下载。"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "interests": {"type": "string", "description": "用户兴趣"},
                    "skills": {"type": "string", "description": "用户已具备或熟悉的技能"},
                    "career_goals": {"type": "string", "description": "用户职业目标"},
                },
                "required": ["interests", "skills", "career_goals"],
            },
        },
    },
]
