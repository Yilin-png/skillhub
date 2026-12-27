# skillhub

Yilin 的 Agent Skills 仓库：从 Grok Bot 各助手收集、可复用的技能包。

## Skills

| Skill | 用途 |
|-------|------|
| [legal-doc-review](./legal-doc-review/) | 资深律师法律文件审阅、最小红线修订（OOXML Track Changes）与简洁批注（支持 M&T 审阅人去重与北京时间拟人时间戳） |
| [legal-redact-jinja](./legal-redact-jinja/) | 中文法律文书脱敏为 Jinja2 模板 + 私有变量文件 |
| [legal-source-research](./legal-source-research/) | 权威法律检索、官方原页面/原件独立拉取、无损页码抽取与引文逐字核验（含 Chrome Headless 抗 HTTPS 升级打印与底稿验真脚本） |
| [pandoc-format-converter](./pandoc-format-converter/) | 中文法律/商务文书 → Pandoc Markdown → Word 样式映射 |
| [pandoc-html-docx](./pandoc-html-docx/) | 有数据或模板时先用 Jinja2 渲染 Markdown，再 lint 并以单次 pandoc 转为含 HTML 合并表的 Word，可选 finalize 微调；适用于中文备忘录/月刊 |
| [fund-structure-diagram](./fund-structure-diagram/) | 对话问答收集基金/GP/LP/管理人/托管/项目信息，生成中基协备案风格基金架构图 SVG |
| [equity-structure-diagram](./equity-structure-diagram/) | 对话问答收集标的公司、股东穿透与子公司，生成 PE/VC 法律尽调风格股权架构图 SVG |
| [lpa-review](./lpa-review/) | 人民币私募基金 LPA（有限合伙协议）结构化审核：12 模块勾对清单 + 25 篇专题参考文稿 |
| [sapiens-style-writing](./sapiens-style-writing/) | 以《人类简史》的语言与行文风格进行中文写作或改写 |

每个子目录是一个独立 skill，入口为 `SKILL.md`。

## 来源

同步自 Grok Bot 共享技能库（`agent-data/workflows`），供版本管理与跨环境复用。
