#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Thin orchestrator: Jinja2 render → write review Markdown → ``build.build()``.

    python scripts/render_and_build.py template.md.j2 -d data.yaml -o out.docx \\
        [--finalize hook.py] [--finalize-context ctx.yaml] [other build.py flags]

The rendered Markdown is written next to the output docx with the same stem
(``out.md``) so it can be reviewed or re-fed to ``build.py``. This does *not*
open a second MD→HTML→DOCX path; it calls the existing ``build.build()``.

If ``--finalize`` is set and ``--finalize-context`` is omitted, the merged
Jinja data is passed to the hook as ``context`` (so ``header_text`` in
``data.yaml`` is enough). An explicit ``--finalize-context`` file replaces
that automatic context.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from build import DEFAULT_CSS, DEFAULT_REF, build, fail  # noqa: E402
from devpython import prefer_venv  # noqa: E402
from render_md import load_data_file, render_template  # noqa: E402


def default_output(template: Path) -> Path:
    name = template.name
    for suf in (".md.j2", ".markdown.j2", ".j2"):
        if name.endswith(suf):
            return template.with_name(name[: -len(suf)] + ".docx")
    return template.with_suffix(".docx")


def main(argv: list[str] | None = None) -> None:
    prefer_venv()
    ap = argparse.ArgumentParser(
        description="Jinja2 渲染 template.md.j2 后调用 build.py 生成 docx。"
                    "未识别的参数会原样传给 pandoc。",
    )
    ap.add_argument("template", type=Path, help="Jinja2 模板（通常为 .md.j2）")
    ap.add_argument("-d", "--data", type=Path, action="append", default=[],
                    help="YAML/JSON 数据（可重复；后出现的覆盖先出现的）")
    ap.add_argument("-o", "--output", type=Path, help="输出 .docx（默认按模板去 .j2 后缀）")
    ap.add_argument("--finalize", type=Path, default=None,
                    help="apply_layout 之后运行的 Python 钩子（也可用环境变量 PANDOC_FINALIZE）")
    ap.add_argument("--finalize-context", type=Path, default=None,
                    help="传给钩子的 JSON/YAML（省略时使用合并后的模板数据）")
    ap.add_argument("--no-strict", dest="strict", action="store_false",
                    help="Jinja2 未定义变量视为空（默认严格报错）")
    ap.add_argument("--reference-doc", type=Path, default=DEFAULT_REF)
    ap.add_argument("--css", type=Path, default=DEFAULT_CSS, help="HTML 预览用 CSS")
    ap.add_argument("--no-html", "--no-keep-html", dest="html", action="store_false",
                    help="不生成 HTML 预览稿")
    ap.add_argument("--keep-html", dest="html", action="store_true",
                    help="生成 HTML 预览稿（默认）")
    ap.add_argument("--no-toc", action="store_true", help="不生成目录")
    ap.add_argument("--toc-depth", type=int, default=2)
    ap.add_argument("--toc-title", default="目录")
    ap.add_argument("--abstract-title", default="摘要")
    ap.add_argument("--no-cover-center", action="store_true", help="首页不垂直居中")
    ap.add_argument("--force", action="store_true", help="lint 有错误也继续构建")
    ap.add_argument("--pandoc", help="pandoc 可执行文件路径")
    ap.add_argument("-v", "--verbose", action="store_true", help="打印 pandoc 命令")
    ap.set_defaults(html=True, strict=True)
    args, extra = ap.parse_known_args(argv)
    bad = [a for a in extra if a.startswith("-o") or a.startswith("--output")]
    if bad:
        fail(f"不支持的参数：{bad}")

    template = args.template
    if not template.is_file():
        fail(f"模板不存在：{template}")
    out = (args.output or default_output(template)).resolve()
    if out.suffix.lower() != ".docx":
        fail(f"输出文件应以 .docx 结尾：{out}")
    rendered_md = out.with_suffix(".md")
    try:
        render_template(template, args.data, rendered_md, strict=args.strict)
    except Exception as e:  # noqa: BLE001
        fail(f"Jinja2 渲染失败：{type(e).__name__}: {e}")
    print(f"[0] 已渲染 {rendered_md}", flush=True)

    hook = args.finalize
    if hook is None:
        env_hook = (os.environ.get("PANDOC_FINALIZE") or "").strip()
        hook = Path(env_hook) if env_hook else None

    if args.finalize_context is not None:
        try:
            ctx = load_data_file(args.finalize_context)
        except Exception as e:  # noqa: BLE001
            fail(f"无法读取 --finalize-context：{e}")
    elif hook is not None:
        # Automatic context = merged Jinja data (reviewable in the YAML/JSON files)
        from render_md import merge_data_files
        ctx = merge_data_files(list(args.data))
    else:
        ctx = None

    build(
        rendered_md, out, reference=args.reference_doc, css=args.css, html=args.html,
        toc=not args.no_toc, toc_depth=args.toc_depth, toc_title=args.toc_title,
        abstract_title=args.abstract_title, cover_center=not args.no_cover_center,
        force=args.force, pandoc=args.pandoc, extra_args=extra, verbose=args.verbose,
        finalize=hook, finalize_context=ctx,
    )


if __name__ == "__main__":
    main()
