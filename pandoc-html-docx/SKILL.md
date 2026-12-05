---
name: pandoc-html-docx
description: >-
  有数据或模板时：Jinja2（.md.j2 + YAML/JSON）先渲染 Markdown，再 lint、单次 pandoc 转 docx（HTML
  合并表）；apply_layout 后可接 Python finalize 做增量 OOXML 微调。无模板仍直接
  build.py。适用于含合并表的中文备忘录/月刊。简单无合并表用 pandoc-format-converter。
---
# Pandoc HTML→DOCX（合并单元格优先）

> 简单无合并表的中文→Markdown→docx 用 [`pandoc-format-converter`](sand-workflow:pandoc-format-converter)（文中 `pandoc-word-convert` 与之对应）。映射细则以该 skill 的 `mapping-rules.md` 为准；冲突时以本 skill 的 `files/layout.md`、`files/delivery-format.md`、`files/jinja-finalize.md` 与 `scripts/build.py` 为准。配套文件在本 skill 目录。

## 推荐管线（有数据/模板时）

```text
data.yaml / JSON ─► template.md.j2 ─Jinja2─► source.md
    ─lint─► pandoc（单次 + html_tables.lua）─► docx ─apply_layout─► 可选 finalize ─► 校验 ─► 原子写入
```

已经写好 `source.md` 时，直接 `scripts/build.py`；不加 `--finalize` 时行为与原来一致。不要另起 MD→HTML→DOCX 两次转换，不要用 python-docx 整篇另存。

依赖：在 skill 根目录 `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`。建议用 `.venv/bin/python`。

```bash
# 已有 Markdown
python scripts/build.py source.md -o output.docx

# 模板 + 数据（渲染稿写在输出旁的 .md）
python scripts/render_and_build.py template.md.j2 -d data.yaml -o output.docx \
    --finalize hook.py

# 示例
python scripts/render_and_build.py examples/jinja/memo.md.j2 -d examples/jinja/data.yaml \
    -o memo.docx --finalize examples/jinja/finalize_header.py
```

`build.ps1`：`.md` 走 `build.py`；`.j2` 转到 `render_and_build.py`。

## Jinja2 要点

- `StrictUndefined`，`autoescape=False`（Markdown 模板）
- HTML 单元格动态文本必须 `|e`：`{{ item.note|e }}`
- 多份 `-d` 深度合并；支持 yaml/json
- 模板仍遵守：标题从 `#` 起、去编号、行内脚注、全角标点；合并表用 HTML，前后空行、顶格；不要写 `{=openxml}` 分页
- 细则见 `files/jinja-finalize.md`

## finalize 钩子

签名 `finalize(docx, context=None) -> dict | None`。在 `apply_layout` 之后、校验之前运行。必须幂等；只用 `ooxml` 做增量修改（页眉、水印等）；**不要**重做封面居中、目录分页、通栏、灰表头、列宽。`--finalize hook.py` 或环境变量 `PANDOC_FINALIZE`；上下文 `--finalize-context`。钩子只能改已有 zip 部件，新增部件若未注册会被丢掉。示例：`examples/jinja/finalize_header.py`。

## 其余规则（依旧）

- 合并表必须 HTML `colspan`/`rowspan`，禁止 pipe-table
- 版式后处理：封面垂直居中、目录/正文分页、表格通栏、灰表头 `#D9D9D9` 居中、智能列宽
- 半自动制表：原文保留；表前不加「结构化对照如下：」
- 完整约定、构建步骤与常见失败见本目录 `SKILL.md`、`files/` 与 `CHANGELOG.md`
