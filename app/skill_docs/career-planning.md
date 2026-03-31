---
name: career-planning
description: "职业规划全流程：多轮收集兴趣、技能、职业目标后，调用 create_career_plan_document 生成可下载 Word；缺一项前禁止生成。"
homepage: ""
metadata:
  openclaw:
    emoji: 📋
    requires:
      bins: []
    install: []
keywords:
  - 职业规划
  - 求职
  - Word
  - docx
  - 报告
  - 兴趣
  - 技能
  - 目标
---

# 职业规划（生成 Word 报告）

本技能描述**从对话到可下载文档的完整流程**。生成文件由服务端 **`create_career_plan_document`** 执行（`app/skills/career_skill.py`：同步智谱生成正文 + `python-docx` 写入磁盘）。Skills **不生成文件**；必须**在信息齐备后调用工具**。

## 何时使用

✅ **USE when:**

- 用户明确提出「职业规划」「求职方向」「适合做什么工作」「帮我写规划报告」等需求。
- 用户愿意分轮提供或补充**兴趣、技能、职业目标**。

❌ **DON'T use when:**

- 用户只要**闲聊行业概念**且不要求文档 → 可先简要回答，**不要**调用生成工具。
- 用户未表示要**可下载报告** → 可先给口头建议；若用户确认要文档，再进入下列收集流程。
- 用户问**天气** → 使用工具 **`get_weather(loc=英文市名等)`**，勿与职业文档混淆。

## 必填三项（缺一不可）

在调用 **`create_career_plan_document`** 之前，你必须通过对话确认以下内容**具体、可用**（不能是「还没想好」「随便」等占位）：

| 字段 | 工具参数名 | 说明 |
|------|------------|------|
| 兴趣 | `interests` | 用户喜欢做什么、关注哪些领域 |
| 技能 | `skills` | 已掌握或可转化的能力、经验 |
| 职业目标 | `career_goals` | 短期/长期职业方向或岗位期望 |

**在任一项未确认前，禁止调用 `create_career_plan_document`。**

## 推荐对话节奏

1. **首响**：表示可以协助，并说明需要了解三方面信息。
2. **逐轮或合并提问**：每次 1～2 个问题，避免问卷压力；可复述用户已给信息并请其确认。
3. **齐备前**：只做澄清与总结，**不调工具**。
4. **齐备后**：调用工具，参数三项与对话最终确认内容一致。

## 工具与下载

| 项目 | 说明 |
|------|------|
| 工具名 | **`create_career_plan_document`** |
| 参数 | `interests`, `skills`, `career_goals`（均为字符串） |
| 成功返回 | JSON：`ok`、`file_id`、`download_url`、`report_preview` 等 |
| 下载接口 | 服务端 `GET /api/career-docs/{file_id}`（见工具返回的 `download_url`） |

工具执行成功后，你需要**流式**向用户说明：报告已生成、如何点击/使用下载链接，并**简要概括**报告要点（勿重复粘贴全文）。

## 调用示例（节选）

**用户**：帮我做一下职业规划。

**助理**（多轮）：分别问清兴趣、技能、职业目标 → 用户逐项回答。

**助理**（三项齐全后）：`create_career_plan_document(interests="…", skills="…", career_goals="…")`。

## 失败与边界

| 情况 | 处理 |
|------|------|
| 工具返回 `ok: false` | 根据 `error` 提示用户补全信息，**不要**假装已生成文件 |
| 用户中途改口 | 以**最新确认**的三项为准再调用 |
| API Key / 模型错误 | 如实说明无法生成附件，可仅给文字建议 |

## 与 get_weather 的关系

- **职业规划** ≠ **天气**；勿用 `get_weather` 回答纯职业问题。
- 用户既问天气又问规划：分步调用 **`get_weather`** 与 **`create_career_plan_document`**（流程独立）。

## 总结

- **skill_id**：`career-planning`
- **必用工具**：信息齐备后 → **`create_career_plan_document`**
- **原则**：先对话收集、再生成文档；**Skill 不能替代工具**，工具返回的 `download_url` 是用户获取 Word 的唯一可靠途径（以服务端配置为准）。
