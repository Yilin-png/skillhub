# Jinja2 渲染与 Python finalize 钩子

有数据文件或可复用模板时，推荐走这条管线；已经写好的 `source.md` 仍直接用 `scripts/build.py`，行为不变。

## 管线

```text
data.yaml / JSON context
        │
        ▼
  template.md.j2  ──Jinja2──►  source.md   （lint 之前；只出 Markdown）
        │
        ▼
  lint_md → pandoc + filters/html_tables.lua + reference.docx
        │
        ▼
  docx_layout.apply_layout   （封面居中、目录分页、通栏、灰表头、列宽）
        │
        ▼
  可选 finalize(docx, context)   （增量 OOXML，不重做上一格的工作）
        │
        ▼
  inspect_docx → 原子写入
```

**不要**另起一条 MD→HTML→DOCX 两次转换（脚注会变成文末链接、公式会丢失）。**不要**用 python-docx 把整份文档另存（容易打乱合并单元格、脚注和目录域）。列宽、灰表头、封面垂直居中、目录/正文分页只由 `apply_layout` 做一次。

分页仍不要在模板里写 `{=openxml}` 分节/分页块，与 `files/layout.md` 的约定相同。

## 依赖

Jinja2 与 PyYAML 不随系统 Python 提供。在 skill 根目录：

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
```

入口脚本在存在 `.venv` 时会优先用 `.venv/bin/python`（Windows 为 `.venv\Scripts\python.exe`）。若运行时提示缺少 `jinja2` 或 `pyyaml`，按上面的命令安装即可。日常调用建议显式使用 venv 解释器：

```bash
.venv/bin/python scripts/render_and_build.py ...
.venv/bin/python tests/run_tests.py
```

## 命令行

只渲染，便于先看 Markdown：

```bash
python scripts/render_md.py template.md.j2 -d data.yaml [-d more.json] -o source.md
```

- `--strict` 为默认（`StrictUndefined`：模板用了未定义变量即失败）
- 多份 `-d` 深度合并，后出现的键覆盖先出现的（列表整段替换，不拼接）
- 支持 `.yaml` / `.yml` / `.json`

一键渲染并构建（把渲染结果写到与输出 docx 同目录、同名 stem 的 `.md`，再调用现有 `build.build()`）：

```bash
python scripts/render_and_build.py template.md.j2 -d data.yaml -o out.docx \
    [--finalize hook.py] [--finalize-context ctx.yaml] \
    [--reference-doc ...] [--no-toc] [--no-html] [--force] [--pandoc ...]
```

已有 `source.md`、只需可选微调时：

```bash
python scripts/build.py source.md -o out.docx --finalize hook.py --finalize-context ctx.yaml
# 或：export PANDOC_FINALIZE=/path/to/hook.py
```

未指定 `--finalize` 且未设置 `PANDOC_FINALIZE` 时，`build.py` 与原来完全一致（已有测试应继续通过）。`scripts/build.ps1` 对 `.md` 仍调用 `build.py`；若源文件以 `.j2` 结尾则转发到 `render_and_build.py`，并支持 `-Data`、`-Finalize`、`-FinalizeContext`。

`render_and_build.py` 在指定了钩子、但未给 `--finalize-context` 时，会把合并后的模板数据作为钩子的 `context`（因此 `data.yaml` 里的 `header_text` 即可驱动示例钩子）。显式的 `--finalize-context` 文件会**取代**这份自动上下文。

## Jinja 规则

1. `autoescape=False`。这是 Markdown 模板，不是 HTML 页面；不要打开 Jinja 的 HTML 自动转义，否则正文里的 `*`、`_`、脚注标记会被改坏。
2. **HTML 表格单元格**里的动态文本必须用 `|e`（或别名 `|cell`）转义：`{{ item.note|e }}`。否则 `<`、`&` 会破坏表格结构。单元格内不要写 Markdown 语法。
3. 模板仍须遵守本 skill 的正文规则：标题从 `#` 起、去掉「一、」「（一）」等编号、行内脚注、中文全角标点；`<table>` 前后各空一行、顶格写；表头用 `<thead>`；表前不加「结构化对照如下：」。
4. **不要**在模板里写 `{=openxml}` 分页/分节；分页由 `apply_layout` 注入。
5. `FileSystemLoader` 以模板所在目录为根，可用 `{% include %}`。
6. 默认 `StrictUndefined`：少传变量宁可变失败，也不要默默留空。YAML 封面字段若含冒号或引号，请在数据里写好引号，或在模板里用引号包住输出。
7. 循环生成表格时让过滤器处理单元格文本；不要把原始用户输入直接插进 HTML。

最小形状（参见 `examples/jinja/memo.md.j2`）：

```markdown
---
title: "{{ title }}"
subtitle: "{{ subtitle }}"
author: "{{ author }}"
date: "{{ date }}"
abstract: |
  {{ abstract }}
---

# {{ section_title }}

导语……主要内容如下：

<table class="mt-plain">
  <thead>
    <tr>
      <th>事项</th>
      <th>说明</th>
    </tr>
  </thead>
  <tbody>
{% for item in items %}
    <tr>
      <td>{{ item.name|e }}</td>
      <td>{{ item.note|e }}</td>
    </tr>
{% endfor %}
  </tbody>
</table>
```

## 钩子约定

模块必须提供：

```python
def finalize(docx: pathlib.Path, context: dict | None = None) -> dict | None:
    ...
```

- 只从**本地文件路径**加载（`importlib.util.spec_from_file_location`），不接受 URL。
- 无钩子路径时 `run_finalize` 直接返回 `{"skipped": True}`，不改文件。
- **必须幂等**：跑两次不能出现「页眉页眉」或层层叠加的属性。
- **不要重做**：封面垂直居中、目录↔正文分页、表格通栏、智能列宽、表头灰底 `#D9D9D9` 与居中。这些已由 `docx_layout.apply_layout` 处理；钩子里再做一遍会互相覆盖。
- 用 `ooxml.Docx` / `set_prop` / `ensure_pr` 等做增量修改，改完写回对应 part 并 `doc.save()`。
- **不要**用 python-docx 整文件打开再另存。
- 适合放在钩子里的：页眉/页脚文案、个别段距、水印、附录分节、自定义文档变量等。
- 返回 `dict`（构建日志在 `-v` 时打印）或 `None`。

示例 `examples/jinja/finalize_header.py`：若 `context` 含非空 `header_text`，则把该字符串写入所有已有的 `word/header*.xml`（替换首段文本，不追加）；没有 `header_text` 则为 no-op。它**不会**从零创建页眉部件或关系；若 `reference.docx` 没有页眉 part，`updated` 为 0。该钩子可安全运行两次。

## 示例

```bash
python scripts/render_and_build.py examples/jinja/memo.md.j2 \
    -d examples/jinja/data.yaml \
    -o /tmp/memo.docx \
    --finalize examples/jinja/finalize_header.py
```

会得到 `/tmp/memo.docx` 与可供审阅的 `/tmp/memo.md`。表头应为灰底居中；页眉为数据里的「示例备忘录（内部稿）」。
