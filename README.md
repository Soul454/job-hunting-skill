# 求职 Skill（job-hunting-skill）

面向全专业大学生 / 应届生的求职全流程 AI Skill：不挑模型，装上即用。

覆盖理工工程、经管商科、职能服务、设计传媒、国企教医科研五大方向，遵循**绝对真实（绝不编造经历与数据）**、**隐私脱敏**与**零 AI 标识**原则。

## 核心能力

1. **写简历 / 改简历**：八维诊断、零实习经历挖掘、原文 vs 优化稿逐条对照（缺项标 `[待补充]`，绝不编造）。
2. **按 JD 定制简历**：提取岗位核心诉求，动态调整模块排序（`education` / `project` / `work` / `balanced`）与中英文/国企/学术版式。
3. **选岗与投递策略**：跨专业对比、校招时间线与能力补齐排期。
4. **面试准备与模拟面试**：自我介绍、STAR 深挖、群面、HR 面与专业技术追问。
5. **面试复盘**：结构化拆解失分点与下一轮行动项。
6. **网申沟通与签约避坑**：网申开放题、打招呼 / 内推 / 谈薪 / 拒 Offer 话术、三方协议与应届生身份避坑。

### 工程化特性
- **确定性排版**：纯黑白段落式 A4 简历（无表格，ATS 友好），支持 `standard` / `public`（国企体制内）/ `academic`（科研升学）三种版式及中英文切换。
- **原照片字节级无损嵌入**：自动提取原简历照片并原样写入，SHA-256 校验防重编码/拉伸。
- **交付前自动门禁校验**：自动检查 AI 生成标识、照片完整性、空白页等问题。

## 快速安装

### 方式一：让你的 AI 助手自动安装（推荐）
直接把本仓库地址发给支持 Skill 的 AI 助手，发送：
> 请帮我安装这个 skill，并告诉我怎么用：https://github.com/Soul454/job-hunting-skill

### 方式二：手动克隆安装
```bash
git clone https://github.com/Soul454/job-hunting-skill.git
```
将 `job-hunting-skill` 整个文件夹放到你所用 AI 工具的 `skills` 目录即可（例如 `~/.claude/skills/`、`~/.gemini/antigravity/skills/`、`~/.agents/skills/` 或项目内的 `.cursor/skills/` 等）。

### 安装 Python 依赖（仅生成 DOCX / 提照片 / 导 PDF 时需要）
如果只使用对话诊断、选岗、面试模拟、话术等功能，**无需安装任何依赖**；如需自动排版导出简历文件，请安装（Python 3.10+）：
```bash
cd job-hunting-skill
pip install -r requirements.txt
```

> **跨平台导出 PDF 说明**：
> - **Windows**：已安装 Microsoft Word 或 WPS 即可自动静默导出 PDF，也支持 LibreOffice。
> - **macOS / Linux**：需安装 [LibreOffice](https://www.libreoffice.org/) 以支持自动导出 PDF；默认中文字体为 `Microsoft YaHei`，未安装该字体时会自动回退到系统默认中文字体。

## 怎么用（开箱示例）

装好后，直接按你的当前需求跟 AI 对话即可（不需要走完全流程）：
- 「帮我诊断一下这份简历，我要投 2026 秋招的后端开发 / 产品经理」
- 「我没有实习经历，只有课设和社团，帮我挖一下可以写进简历的亮点」
- 「这是目标岗位的 JD 和我的简历，帮我按 JD 定制一版并导出 Word 和 PDF」
- 「明天有字节/国企一面，帮我做 15 分钟模拟面试，结束后给我复盘」
- 「HR 发来两方/三方协议，帮我看看有哪些需要注意的避坑点」

## 目录结构

```text
job-hunting-skill/
├── SKILL.md                 # Skill 入口与按需加载路由
├── requirements.txt         # Python 排版与校验脚本依赖
├── references/
│   ├── profile-schema.md    # 跨会话求职档案规范（求职档案.json）
│   ├── reviewer-gate.md     # 交付前独立审查门禁清单
│   ├── workflows/           # 四大核心工作流（简历、选岗、网申沟通、面试）
│   └── packs/               # 五大专业/岗位领域包
└── scripts/
    ├── extract_photo.py     # 从原 DOCX/PDF 无损提取证件照
    ├── build_resume.py      # 生成纯黑白段落式 DOCX/PDF 简历
    └── verify_resume.py     # 交付前自动化质量检查（防 AI 标识、校验照片字节）
```

## 声明

- 简历所有内容必须基于个人真实经历，切勿虚构。
- 涉及三方协议、应届生身份、落户等政策类信息时，请以学校就业中心和当地官方最新规定为准。

License: MIT
