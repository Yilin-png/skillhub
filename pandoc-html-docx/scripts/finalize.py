#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Optional Word finalize hook, run after ``apply_layout`` and before ``inspect_docx``.

Hook contract
-------------
A hook is a *local* Python file exposing::

    def finalize(docx: Path, context: dict | None = None) -> dict | None: ...

- Idempotent: running it twice must not duplicate text or stack properties.
- Incremental OOXML only. Reuse ``ooxml.py`` / ``docx_layout.py`` helpers
  (``Docx``, ``XmlPart``, ``set_prop``, ``ensure_pr``, …).
- Do **not** redo cover vertical centering, TOC/body page breaks, table
  full-width, column widths, or gray/centered headers — ``apply_layout``
  already did those; a second pass can fight the first.
- Do **not** wholesale rewrite or ``save()`` the document with python-docx
  (it can break merged cells, footnotes, and TOC fields).
- If no hook path is given, ``run_finalize`` is a no-op.
- Hooks are loaded with ``importlib`` from a local filesystem path only
  (no URLs, no dynamic install).
"""
from __future__ import annotations

import hashlib
import importlib.util
import sys
from pathlib import Path
from types import ModuleType

SCRIPTS = Path(__file__).resolve().parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))


def load_hook(path: Path | str) -> ModuleType:
    """Import a finalize hook from a local file path only."""
    hook_path = Path(path).expanduser()
    # Refuse anything that looks like a URL; only a real local file is accepted.
    if "://" in str(path):
        raise ValueError(f"钩子必须是本地文件路径，不能是 URL：{path}")
    hook_path = hook_path.resolve()
    if not hook_path.is_file():
        raise FileNotFoundError(f"finalize 钩子不存在或不是文件：{hook_path}")
    key = hashlib.sha1(str(hook_path).encode("utf-8")).hexdigest()[:12]
    mod_name = f"phd_finalize_hook_{key}"
    spec = importlib.util.spec_from_file_location(mod_name, hook_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"无法从本地路径加载钩子：{hook_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = module
    spec.loader.exec_module(module)
    fn = getattr(module, "finalize", None)
    if not callable(fn):
        raise AttributeError(
            f"钩子必须提供可调用的 finalize(docx, context=None)：{hook_path}"
        )
    return module


def run_finalize(
    docx: Path,
    hook_path: Path | str | None,
    context: dict | None = None,
) -> dict:
    """Run ``finalize(docx, context)`` if ``hook_path`` is set; otherwise no-op.

    Returns a dict: ``{"skipped": True}`` when no hook is given; otherwise the
    hook's return value, or ``{"ok": True}`` if the hook returned ``None``.
    """
    if hook_path is None or str(hook_path).strip() == "":
        return {"skipped": True}
    module = load_hook(hook_path)
    result = module.finalize(Path(docx), context)
    if result is None:
        return {"ok": True}
    if not isinstance(result, dict):
        return {"ok": True, "result": result}
    return result
