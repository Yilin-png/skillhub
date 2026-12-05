#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Render a Markdown Jinja2 template to UTF-8 ``source.md``.

This step sits *before* ``lint_md`` / ``build.py``. It only produces Markdown
that obeys the skill's writing rules; it never writes Word.

    python scripts/render_md.py template.md.j2 -d data.yaml [-d more.json] -o source.md

Environment: ``FileSystemLoader`` on the template's parent directory,
``StrictUndefined`` (default; ``--strict``), ``autoescape=False`` (this is a
Markdown template, not an HTML page).

Filters:
  e, cell  HTML-escape text for use inside HTML table cells, e.g. ``{{ item.note|e }}``.
           ``None`` becomes an empty string. Autoescape is off, so cell text
           that may contain ``<``, ``&``, ``>`` *must* use ``|e`` (or ``|cell``).

Multiple ``--data`` files are deep-merged; later files override earlier keys.
Supported suffixes: ``.yaml`` / ``.yml`` / ``.json``. Helpers are generic
(no client-specific names).
"""
from __future__ import annotations

import argparse
import html
import json
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from devpython import missing_deps, prefer_venv  # noqa: E402


def html_escape(value: object) -> str:
    """HTML-escape ``value`` for table cell text. ``None`` → ``\"\"``."""
    if value is None:
        return ""
    return html.escape(str(value), quote=True)


def load_data_file(path: Path) -> dict:
    """Load a mapping from ``.yaml``/``.yml``/``.json``. Empty file → ``{}``."""
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"数据文件不存在：{path}")
    text = path.read_text(encoding="utf-8-sig")
    suffix = path.suffix.lower()
    if suffix == ".json":
        data = json.loads(text) if text.strip() else {}
    elif suffix in {".yaml", ".yml"}:
        try:
            import yaml
        except ImportError:
            missing_deps("pyyaml")
        data = yaml.safe_load(text)
    else:
        raise ValueError(
            f"不支持的数据文件格式：{path.name}（请使用 .yaml / .yml / .json）"
        )
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise ValueError(f"数据文件顶层必须是映射（对象/字典）：{path}")
    return data


def deep_merge(base: dict, override: dict) -> dict:
    """Recursive merge; later values replace earlier ones. Lists are replaced, not concatenated."""
    out = dict(base)
    for key, val in override.items():
        if key in out and isinstance(out[key], dict) and isinstance(val, dict):
            out[key] = deep_merge(out[key], val)
        else:
            out[key] = val
    return out


def merge_data_files(paths: list[Path]) -> dict:
    data: dict = {}
    for p in paths:
        data = deep_merge(data, load_data_file(p))
    return data


def build_env(template_dir: Path, *, strict: bool = True):
    try:
        import jinja2
    except ImportError:
        missing_deps("jinja2")
    undefined = jinja2.StrictUndefined if strict else jinja2.Undefined
    env = jinja2.Environment(
        loader=jinja2.FileSystemLoader(str(template_dir)),
        undefined=undefined,
        autoescape=False,  # Markdown template: do not auto-escape
        keep_trailing_newline=True,
    )
    env.filters["e"] = html_escape
    env.filters["cell"] = html_escape
    return env


def render_template(
    template: Path,
    data_files: list[Path],
    output: Path | None = None,
    *,
    strict: bool = True,
    context: dict | None = None,
) -> str:
    """Render ``template`` and optionally write UTF-8 ``output``. Returns the text."""
    template = Path(template)
    if not template.is_file():
        raise FileNotFoundError(f"模板不存在：{template}")
    data = merge_data_files([Path(p) for p in data_files])
    if context:
        data = deep_merge(data, context)
    env = build_env(template.parent, strict=strict)
    text = env.get_template(template.name).render(data)
    if not text.endswith("\n"):
        text += "\n"
    if output is not None:
        output = Path(output)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(text, encoding="utf-8")
    return text


def main(argv: list[str] | None = None) -> None:
    prefer_venv()
    ap = argparse.ArgumentParser(
        description="用 Jinja2 将 template.md.j2 + YAML/JSON 渲染为 source.md"
                    "（autoescape 关闭；表格单元格请用 |e 转义）",
    )
    ap.add_argument("template", type=Path, help="Jinja2 模板（通常为 .md.j2）")
    ap.add_argument("-d", "--data", type=Path, action="append", default=[],
                    help="YAML/JSON 数据（可重复；后出现的覆盖先出现的）")
    ap.add_argument("-o", "--output", type=Path, required=True, help="输出 .md")
    ap.add_argument("--strict", dest="strict", action="store_true", default=True,
                    help="未定义变量时报错（默认）")
    ap.add_argument("--no-strict", dest="strict", action="store_false",
                    help="未定义变量视为空（不推荐）")
    args = ap.parse_args(argv)
    try:
        render_template(args.template, args.data, args.output, strict=args.strict)
    except Exception as e:  # noqa: BLE001
        # StrictUndefined raises jinja2.UndefinedError, a subclass of Exception
        name = type(e).__name__
        print(f"error: {name}: {e}", file=sys.stderr, flush=True)
        raise SystemExit(1)
    print(f"wrote {args.output}", flush=True)


if __name__ == "__main__":
    main()
