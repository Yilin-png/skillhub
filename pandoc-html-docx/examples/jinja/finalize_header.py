#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Example finalize hook: write ``context['header_text']`` into existing headers.

Contract (see scripts/finalize.py and files/jinja-finalize.md):

- ``finalize(docx, context=None) -> dict | None``
- If ``context`` has no non-empty ``header_text``, this is a no-op.
- Idempotent: running twice replaces header text, it does not append.
- Uses ``ooxml.Docx`` only; does not resave with python-docx.
- Does **not** redo cover centering, TOC breaks, table widths, or gray headers.

The hook updates every existing ``word/header*.xml`` part (default / first /
even, if present). It will not create header parts or relationships from
scratch — if the reference document has no headers, ``updated`` is 0.
"""
from __future__ import annotations

import sys
import xml.etree.ElementTree as ET
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from ooxml import Docx, w  # noqa: E402

XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"


def _set_paragraph_text(paragraph: ET.Element, text: str) -> None:
    """Replace runs in ``paragraph`` with a single run containing ``text``."""
    for run in list(paragraph.findall(w("r"))):
        paragraph.remove(run)
    run = ET.Element(w("r"))
    t = ET.SubElement(run, w("t"))
    t.text = text
    if text != text.strip():
        t.set(XML_SPACE, "preserve")
    paragraph.append(run)


def _set_header_text(part, text: str) -> None:
    paragraphs = [el for el in part.root if el.tag == w("p")]
    if not paragraphs:
        paragraphs = [ET.SubElement(part.root, w("p"))]
    _set_paragraph_text(paragraphs[0], text)
    # Clear leftover runs in later paragraphs so a second run cannot leave
    # stale text behind if a previous version wrote into more than one para.
    for p in paragraphs[1:]:
        for t in p.iter(w("t")):
            t.text = None


def finalize(docx: Path, context: dict | None = None) -> dict:
    text = ""
    if isinstance(context, dict):
        raw = context.get("header_text")
        if raw is not None:
            text = str(raw).strip()
    if not text:
        return {"skipped": True, "reason": "no header_text"}

    doc = Docx(Path(docx))
    updated = 0
    for name in list(doc.parts):
        base = name.replace("\\", "/").split("/")[-1]
        if not (name.replace("\\", "/").startswith("word/header") and base.endswith(".xml")):
            continue
        part = doc.xml(name)
        if part is None:
            continue
        # Idempotent: rewriting the same string is a no-op on visible text.
        _set_header_text(part, text)
        doc.parts[name] = part.tobytes()
        updated += 1
    doc.save()
    return {"updated": updated, "header_text": text}
