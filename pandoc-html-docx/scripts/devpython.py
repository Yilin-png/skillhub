#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Prefer the skill-root .venv interpreter; give a clear hint if deps are missing.

Call ``prefer_venv()`` only from a script's ``main()`` (never at import time),
so unit tests that import these modules are not re-executed.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent
INSTALL_HINT = "python3 -m venv .venv && .venv/bin/pip install -r requirements.txt"


def venv_python(root: Path | None = None) -> Path | None:
    root = Path(root or SKILL_ROOT)
    for rel in (".venv/bin/python", ".venv/Scripts/python.exe", ".venv/Scripts/python"):
        p = root / rel
        if p.is_file():
            return p
    return None


def prefer_venv() -> None:
    """Re-exec under skill-root ``.venv`` when it exists and we are not already it."""
    py = venv_python()
    if py is None:
        return
    try:
        if Path(sys.executable).resolve() == py.resolve():
            return
    except OSError:
        pass
    os.execv(str(py), [str(py), *sys.argv])


def missing_deps(packages: str = "jinja2 或 pyyaml") -> "NoReturn":  # type: ignore[name-defined]
    print(
        f"error: 缺少 {packages}。请在 skill 根目录运行：\n  {INSTALL_HINT}",
        file=sys.stderr,
        flush=True,
    )
    raise SystemExit(1)
