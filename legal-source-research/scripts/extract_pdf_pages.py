#!/usr/bin/env python3
"""
extract_pdf_pages.py — Lossless primary-source PDF relevant-page extractor.

Extracts exact 1-indexed original pages (e.g., cover page + cited analysis pages)
from an untouched official PDF (such as an IPO legal opinion, exchange inquiry reply,
or court judgment) via PyMuPDF `insert_pdf()` without re-rendering, watermarking,
or prepending any self-built cover page.

Optionally archives a byte-for-byte copy of the untouched full original PDF into a
dedicated raw archive folder (e.g., `原始完整PDF原件/`) with SHA-256 verification.

Example:
  python extract_pdf_pages.py \
    --src "raw_opinion.pdf" \
    --pages "1,49-53" \
    --out "04_案例_上交所官源_补充法律意见书_原件第1页及第49-53页.pdf" \
    --archive-full-dir "原始完整PDF原件"
"""

import argparse
import hashlib
import shutil
import sys
from pathlib import Path
from typing import List


def parse_page_spec(spec: str, total_pages: int) -> List[int]:
    """Parse 1-indexed page ranges like '1,4,62,74-80' into 0-indexed page indices."""
    indices: List[int] = []
    seen = set()
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a_str, b_str = part.split("-", 1)
            a, b = int(a_str.strip()), int(b_str.strip())
            if a < 1 or b < a or b > total_pages:
                raise ValueError(f"Page range '{part}' out of bounds (1..{total_pages})")
            for p in range(a, b + 1):
                if p - 1 not in seen:
                    indices.append(p - 1)
                    seen.add(p - 1)
        else:
            p = int(part)
            if p < 1 or p > total_pages:
                raise ValueError(f"Page '{p}' out of bounds (1..{total_pages})")
            if p - 1 not in seen:
                indices.append(p - 1)
                seen.add(p - 1)
    if not indices:
        raise ValueError("No valid pages specified.")
    return indices


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Losslessly extract exact untouched pages from a primary official PDF."
    )
    parser.add_argument("--src", required=True, help="Path to full untouched official PDF")
    parser.add_argument("--pages", required=True, help="1-indexed page spec, e.g. '1,49-53'")
    parser.add_argument("--out", required=True, help="Output PDF path for extracted pages")
    parser.add_argument(
        "--archive-full-dir",
        default=None,
        help="Optional directory to archive a byte-for-byte copy of the untouched full PDF",
    )
    args = parser.parse_args()

    try:
        import pymupdf  # type: ignore
    except ImportError:
        try:
            import fitz as pymupdf  # type: ignore
        except ImportError:
            print("ERROR: PyMuPDF is required. Install with: pip install pymupdf", file=sys.stderr)
            return 2

    src_path = Path(args.src).resolve()
    out_path = Path(args.out).resolve()
    if not src_path.is_file():
        print(f"ERROR: Source PDF not found: {src_path}", file=sys.stderr)
        return 2

    src_doc = pymupdf.open(str(src_path))
    try:
        total = len(src_doc)
        page_indices = parse_page_spec(args.pages, total)

        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_doc = pymupdf.open()
        try:
            for idx in page_indices:
                out_doc.insert_pdf(src_doc, from_page=idx, to_page=idx)
            out_doc.save(str(out_path), garbage=3, deflate=True)
        finally:
            out_doc.close()
    finally:
        src_doc.close()

    print(
        f"[PASS] Extracted {len(page_indices)}/{total} original pages ({args.pages}) "
        f"-> {out_path} ({out_path.stat().st_size:,}B)"
    )

    if args.archive_full_dir:
        arch_dir = Path(args.archive_full_dir).resolve()
        arch_dir.mkdir(parents=True, exist_ok=True)
        dst_full = arch_dir / src_path.name
        if dst_full != src_path:
            shutil.copy2(src_path, dst_full)
        h_src = sha256_file(src_path)
        h_dst = sha256_file(dst_full)
        if h_src != h_dst:
            print("ERROR: SHA-256 mismatch when archiving full PDF!", file=sys.stderr)
            return 1
        print(f"[PASS] Archived untouched full original PDF -> {dst_full} (sha256={h_dst[:16]}...)")

    return 0


if __name__ == "__main__":
    sys.exit(main())
