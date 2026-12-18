# 求职档案规范（`求职档案.json` · v1.2）

> 单次建档、全流程共享：选岗、改简历、路线排期、模拟面试与 Offer 决策均读写工作空间内的 `求职档案.json`。仅在环境支持读写时持久化；空串/空数组/null 表示未收集，禁自行推断填充。

## 字段结构速查

| 顶级键 | 类型 | 核心子字段与用途 |
|---|---|---|
| `schema_version` / `last_updated` | string | `"1.2"` 与最后更新日期 `YYYY-MM-DD` |
| `basic_info` | object | `name`, `phone`, `email`, `city`, `portfolio_url`, `photo_source`；国企按需：`political_status`, `hometown`, `birth_ym`（默认空，非国企不展示） |
| `career_goal` | object | `domain_pack`（5 选 1）, `target_roles[]`, `industries[]`, `target_locations[]`, `job_type`, `resume_language`（`zh-CN`/`en`）, `resume_style`（`standard`/`public`/`academic`）, `weekly_hours_available` |
| `education[]` | array | `school`, `major`, `degree`, `period`, `highlights[]` |
| `work_experience[]` / `internships[]` | array | `company`, `role`, `period`, `bullets[]` |
| `projects[]` | array | `name`, `role`, `period`, `bullets[]`（支持 `{label, text}` 或纯文本） |
| `campus_practice[]` | array | `organization`, `role`, `period`, `bullets[]`（社团/志愿/兼职，标真实性质） |
| `publications[]` | array | `title`, `venue`, `author_role`, `status`（如实注明一作/二作与已发表/在投） |
| `skills[]` | array | `{name, level, evidence, last_confirmed}` 或 `{category, items}`（level 四级：了解/学习使用过/能够实践/熟练） |
| `certificates_and_awards[]` | array | `{name, date}` 或字符串（证书写明已获/通过科目/备考） |
| `target_jds[]` | array | `id`, `company`, `role`, `tier`（冲刺/匹配/保底）, `match_summary`, `expression_gaps[]`, `capability_gaps[]`, `last_evaluated` |
| `roadmap` | object | `current_stage`, `target_deadline`, `milestones[{stage, goal, deliverable, acceptance_criteria, due_date, status}]` |
| `improvement_tasks[]` | array | `id`, `jd_requirement`, `gap_source`, `deliverable`, `acceptance_criteria`, `estimated_hours`, `status`, `verified_evidence` |
| `interview_logs[]` | array | `date`, `company_or_type`, `round`, `strengths[]`, `weaknesses[]`, `action_items[]` |
| `offers[]` | array | `company`, `role`, `city`, `compensation_summary`, `pros[]`, `risks[]`, `open_questions[]` |
| `open_questions[]` / `consent_and_notes` | mixed | 待确认事项；`{user_confirmed, notes}` |

## 维护红线
1. 严禁写入身份证号、银行卡号、详细家庭住址等敏感信息。
2. 重要字段（目标、经历事实、技能等级、里程碑）更新前须向用户说明并获确认；仅做纯简历排版时动态过程字段保持为空即可。
