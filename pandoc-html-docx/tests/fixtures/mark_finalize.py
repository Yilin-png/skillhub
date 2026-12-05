#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Test hook: record whether layout already applied, via a settings docVar."""
from __future__ import annotations

import sys
import xml.etree.ElementTree as ET
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from inspect_docx import inspect  # noqa: E402
from ooxml import Docx, w, wattr  # noqa: E402

MARKER = "phd-finalize-marker"


def finalize(docx: Path, context: dict | None = None) -> dict:
    rep = inspect(Path(docx))
    after_layout = any(t.get("headerGray") for t in rep.get("tables") or [])
    # Also treat a cover/toc section split as evidence when there is no table.
    if not after_layout and rep.get("sections") and "center" in (rep.get("sections") or []):
        after_layout = True
    value = "after_layout=yes" if after_layout else "after_layout=no"
    if isinstance(context, dict) and context.get("marker_extra"):
        value += f";extra={context['marker_extra']}"

    doc = Docx(Path(docx))
    part = doc.xml("word/settings.xml")
    if part is None:
        raise RuntimeError("word/settings.xml 不存在，无法写入测试标记")
    root = part.root
    doc_vars = root.find(w("docVars"))
    if doc_vars is None:
        doc_vars = ET.Element(w("docVars"))
        # Insert near the start; settings schema is loose enough for tests.
        root.insert(0, doc_vars)
    found = None
    for var in doc_vars.findall(w("docVar")):
        if var.get(wattr("name")) == MARKER:
            found = var
            break
    if found is None:
        found = ET.SubElement(doc_vars, w("docVar"))
        found.set(wattr("name"), MARKER)
    found.set(wattr("val"), value)
    doc.parts["word/settings.xml"] = part.tobytes()
    doc.save()
    return {"after_layout": after_layout, "marker": value}
