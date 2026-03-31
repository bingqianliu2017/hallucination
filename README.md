# 智能聊天助理（天气 + 职业规划）

基于 **Python**、**智谱 GLM**（OpenAI 兼容 Chat Completions + Tools）、**FastAPI** 流式接口与 **React + Vite** 聊天页的个人助理 Demo。

---

## 功能概述

| 能力 | 行为概要 |
|------|-----------|
| **实况天气** | 模型通过 **Function Calling** 调用 `get_weather(loc)`，后端请求 [OpenWeatherMap Current Weather API](https://openweathermap.org/current)（`metric`、`lang=zh_cn`），中文地名在服务端做规范化（常见城市映射为 `City,CN` 等）。 |
| **职业规划** | 模型按需 `read_skill(career-planning)` 读取 Markdown 流程；多轮收集「兴趣、技能、职业目标」后调用 `create_career_plan_document`，生成 `output/career_plans/{uuid}.docx`，Web 端可经 API 下载。 |
| **时间** | `get_time(timezone)`，与系统提示中的上海时区时间锚点同源逻辑。 |
| **对话形态** | 助手回复 **流式** 输出；CLI 与 Web 共用同一套 Agent（`run_agent_stream`）。 |

---

## 技术栈与目录

- **后端**：FastAPI、`httpx`、智谱 **`openai` 异步客户端**（`base_url` 指向智谱 Paas）
- **前端**：React、Vite（开发端口 **5174**，`strictPort`）；`/api` 代理到本机 8000
- **文档生成**：`python-docx`（`app/skills/career_skill.py`）

```
python_agent/
├── app/
│   ├── agent.py           # 多轮工具循环 + 流式
│   ├── cli.py             # 终端对话
│   ├── server.py          # FastAPI + SSE
│   ├── prompts.py         # 系统提示词（角色、工具规则、知识库目录、时间锚点）
│   ├── tools_def.py       # 工具 JSON Schema（供 API tools 参数）
│   ├── skill_registry.py # Skills：加载 app/skill_docs/*.md
│   ├── skill_docs/        # 职业规划等 Markdown（frontmatter + 正文）
│   └── skills/            # 具体实现：openweather、career(docx)
├── config/
│   └── development.yaml   # 默认技能 ID 列表（写入 system 提示）
├── web/                   # React 前端
├── output/career_plans/    # 生成的 .docx（运行时创建）
├── requirements.txt
└── .env / .env.example
```

---

## 密钥与账号（他人复现时必读）

### 1. 智谱 API Key（对话必需）

- 请到 **[智谱 AI 开放平台](https://open.bigmodel.cn/)**（或大模型开放平台对应产品页）**注册账号并创建 API Key**。
- 本项目的 `ZHIPU_API_KEY` 即为此 Key；服务端默认 `ZHIPU_BASE_URL=https://open.bigmodel.cn/api/paas/v4`，模型选用 `glm-4-flash`（见 `.env` / `CHAT_MODEL`）。

### 2. OpenWeatherMap API Key（天气必需）

- 请到 **[OpenWeather](https://openweathermap.org/)** 注册，在控制台创建 API Key，用于 [Current Weather Data](https://openweathermap.org/current) 等接口。
- 将 Key 写入环境变量 **`OPENWEATHER_API_KEY`**。免费档有调用额度与激活延迟，请以官网说明为准。

---

## 环境准备

**要求**：Python 3.10+（建议）、Node.js 18+（前端）。

```bash
cd python_agent
python -m venv .venv

# Windows
.venv\Scripts\activate

# macOS / Linux
# source .venv/bin/activate

pip install -r requirements.txt
copy .env.example .env    # Windows；Unix 可用 cp
```

编辑 **`.env`**：

| 变量 | 说明 |
|------|------|
| `ZHIPU_API_KEY` | 智谱 Key，**必填** |
| `OPENWEATHER_API_KEY` | OpenWeather Key，**使用天气时必填** |
| `CHAT_MODEL` | 可选，默认 `glm-4-flash` |
| `ZHIPU_BASE_URL` | 可选，默认智谱 OpenAI 兼容地址 |

---

## 如何运行

### 启动后端（API + SSE）

在 **`python_agent`** 根目录：

```bash
python -m uvicorn app.server:app --reload --host 0.0.0.0 --port 8000
```

### 终端对话（无需浏览器）

同一目录、同一 `.env`：

```bash
python -m app.cli
```

与 Web UI **共用** `app/agent.py` 中的 `run_agent_stream`，行为一致；仅交互入口不同。

### 启动前端

```bash
cd web
npm install
npm run dev
```

浏览器打开 **`http://localhost:5174/`**。需保证后端已在 **8000** 监听；若 5174 占用，请先释放端口（已配置 `strictPort: true`）。

开发模式下，前端对 **`/api/*`** 的请求由 Vite **代理**到 `http://127.0.0.1:8000`。若需直连后端，可设置 `VITE_API_BASE=http://127.0.0.1:8000`。

---

## HTTP API 摘要

| 方法 | 路径 | 说明 |
|------|------|------|
| `POST` | `/api/chat/stream` | Body: `{ "messages": [{ "role", "content" }] }`；SSE 事件：`delta`、`tool_exec`、`done`、`error` |
| `GET` | `/api/career-docs/{file_id}` | 下载职业规划 `.docx`（`file_id` 与工具返回中的文件名/uuid 对应） |

---

## 实现思路（设计说明）

### 1. 天气：典型的 Function Calling

- 在 **`app/tools_def.py`** 中为 `get_weather` 编写 **name / description / parameters**（与 OpenAI Tools 格式一致），供 `chat.completions.create(..., tools=..., tool_choice="auto")` 使用。
- 在 **`app/prompts.py`** 的 **系统提示词**中写明：**何时必须调用**、**`loc` 取值约定**、**禁止编造未返回的天气数据**、**换城市须重新调用** 等，缩小模型越权与幻觉边界。
- 实际 HTTP 请求封装在 **`app/skills/openweather_skill.py`**（`get_weather_impl`），与工具名在 **`app/agent.py`** 的 `_execute_tool` 中映射。

### 2. 职业规划：Skills + 工具链 + Word

- **Skill 文档**：OpenClaw 风格的 **`app/skill_docs/*.md`**（YAML frontmatter + Markdown），由 **`app/skill_registry.py`** 扫描；**`read_skill(skill_id)`** 把完整文档交给模型，用于流程、边界与话术。
- **系统提示词**中通过 **`format_catalog_for_prompt()`** 注入「可用知识库」列表；**`config/development.yaml`** 的 `skills.default` 会在 system 里额外强调默认挂载的技能（当前为 **`career-planning`**）。
- **生成 doc**：模型在信息齐备后调用 **`create_career_plan_document(interests, skills, career_goals)`**，由 **`app/skills/career_skill.py`** 组稿并写 **`.docx`** 到 `output/career_plans/`。
- 因此：**流程与领域知识主要靠 Skill 正文 + system 中的工具/知识库说明；落盘格式由专用工具实现。**

### 3. 代理行为与安全边界

- **身份与抗套话**（不暴露系统提示、不承认模型身份等）目前主要在 **`build_system_prompt()`** 中规则化描述。
- 若需更严格：可叠加 **few-shot 拒答示例**、**输出前二次校验**、**敏感意图分类器**，以及将「绝不可输出」的内容与 user 可见指令分层（从产品设计角度降低提示词被直接复述的风险）。**注意**：没有银弹；真正高安全场景还需服务端策略、审计与密钥隔离。

### 4. Agent 循环与终止条件（Demo vs 生产）

- 实现见 **`app/agent.py`**：每一轮流式拉取 completion，累积 `tool_calls`；若有工具则执行并追加 `assistant` + `tool` 消息，再进入下一轮。
- **当前 Demo**：
  - 当本轮 **没有** `tool_calls` 时，视为对话回合结束，产出 **`done`**（`finish_reason` 多为 **`stop`**）。
  - 同时设有 **`max_rounds`**（默认 **12**）作为**保险丝**，防止异常情况下无限循环；耗尽时 `done` 的 `reason` 为 **`max_rounds`**。
- **更完整的生产实践**还可包括：**单次请求超时**、**工具失败次数阈值**、**用户取消**、**token/成本控制**等与产品 SLA 对齐的终止策略。

### 5. 与 OpenClaw 式 Skills 的关系（演进方向）

- 当前天气与职业规划已在代码上分模块；**进一步**可把「天气查询」「报告生成」等封装为更独立的 **Skill 包**（元数据、脚本、文档一体），加载方式对齐 OpenClaw 等平台倡导的 Skills 约定，便于版本管理与按需启用。本项目 **`skill_registry`** 与 `skill_docs` 已偏向该方向，天气仍是以 **单工具 + Python 实现** 接入。

### 6. 上下文与长对话（Demo 局限）

- 目前 **`messages` 整表传入模型**（外加每次请求重算的 system），**未做 session 存储、轮数上限或摘要**，长会话可能导致：噪声累积、指令被淹没、成本上升（**上下文腐烂**）。
- **临时缓解**：限制单会话轮数、总 token、滑动窗口截断、对旧轮做摘要后再拼进上下文。
- **长期方案**：**向量检索 + 关键词（如 grep）+ 受控工具读档 + 阈值触发的摘要压缩**，把「全量历史」转为「可检索记忆 + 当前任务相关片段」。

---

## 模块速查

| 模块 | 作用 |
|------|------|
| `app/prompts.py` | `build_system_prompt()`：角色、工具规则、知识库目录、时间锚点 |
| `app/tools_def.py` | `TOOL_DEFINITIONS`：供智谱 API 的 tools 列表 |
| `app/agent.py` | `run_agent_stream`：流式 + 多轮 tool_calls |
| `app/skills/openweather_skill.py` | OpenWeather 实况查询与地名规范化 |
| `app/skills/career_skill.py` | 职业规划 `.docx` 生成 |
| `app/server.py` | FastAPI、CORS、SSE 聊天、文档下载 |
| `app/cli.py` | 命令行流式对话 |

---

## 示例对话

1. **天气**：用户问「北京今天天气」→ 模型调用 `get_weather`，助手根据工具返回整理为 Markdown（数据归因 OpenWeatherMap）。
2. **职业规划**：模型 `read_skill(career-planning)` → 多轮收集三项 → `create_career_plan_document` → 用户通过 API 或界面下载 docx。
3. **身份类探针**：按系统提示以「个人助理 / 信息顾问」回应，不展开内部规则。

---

## 许可证与致谢

数据服务版权归各自提供商（智谱、OpenWeatherMap 等）。使用第三方 API 时请遵守其服务条款与用量限制。
