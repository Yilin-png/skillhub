#!/usr/bin/env python3
"""
fetch_official_source.py — Authoritative legal primary-source fetcher & verifier.

Modes:
  1. print    : Print a live authoritative webpage directly to native PDF via Chrome/Edge Headless
                (with anti-HTTPS-upgrade flags for legacy Chinese http:// gov portals and isolated
                user-data-dir; preserves native browser header/footer URL & timestamp evidence).
  2. download : Stream untouched official binary files (PDF/DOCX/DOC/XLSX) with strict magic-byte
                and minimum-size validation so HTML 404/403 pages never masquerade as binaries.
  3. batch    : Execute a JSON manifest of print/download jobs and emit a pass/fail summary.
  4. verify   : Audit an entire archive directory for valid PDFs/DOCX/DOC, rejecting empty files,
                corrupt binaries, or captured browser error/404/403 pages.

Requirements:
  - Python 3.9+ (stdlib for print/download/batch)
  - Google Chrome / Microsoft Edge / Chromium installed locally (for `print`)
  - Optional: `pymupdf` (`pip install pymupdf`) for deep text-layer error scanning in `verify`
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path
from typing import Optional, Tuple

MAGIC_SIGNATURES = {
    ".pdf": (b"%PDF-",),
    ".docx": (b"PK\x03\x04", b"PK\x05\x06"),
    ".xlsx": (b"PK\x03\x04", b"PK\x05\x06"),
    ".doc": (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1",),
    ".xls": (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1",),
}

ERROR_MARKERS = [
    "ERR_BLOCKED_BY_CLIENT",
    "ERR_CONNECTION_REFUSED",
    "ERR_CONNECTION_TIMED_OUT",
    "ERR_NAME_NOT_RESOLVED",
    "ERR_SSL_PROTOCOL_ERROR",
    "无法访问此网站",
    "此站点无法提供安全连接",
    "404 Not Found",
    "403 Forbidden",
    "502 Bad Gateway",
    "503 Service Temporarily Unavailable",
    "您访问的页面不存在",
    "页面未找到",
]

DEFAULT_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)


def find_browser(explicit: Optional[str] = None) -> str:
    if explicit and os.path.isfile(explicit):
        return explicit
    candidates = [
        # Windows Chrome / Edge
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        # macOS Chrome / Edge
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    ]
    for path in candidates:
        if path and os.path.isfile(path):
            return path
    for cmd in ("google-chrome", "chromium", "chromium-browser", "chrome", "msedge"):
        found = shutil.which(cmd)
        if found:
            return found
    raise FileNotFoundError(
        "No Chrome/Edge/Chromium executable found. Pass --browser /path/to/chrome."
    )


def inspect_pdf_quality(pdf_path: Path) -> Tuple[bool, str]:
    """Validate PDF magic header, size, and (if pymupdf available) page count & error-page scan."""
    if not pdf_path.is_file():
        return False, "File does not exist"
    size = pdf_path.stat().st_size
    if size < 2048:
        return False, f"File too small ({size} bytes)"
    with open(pdf_path, "rb") as f:
        head = f.read(8)
    if not head.startswith(b"%PDF-"):
        return False, f"Invalid PDF header: {head!r}"

    try:
        import pymupdf  # type: ignore
    except ImportError:
        try:
            import fitz as pymupdf  # type: ignore
        except ImportError:
            return True, f"OK (size={size}B; install pymupdf for text-layer scan)"

    try:
        doc = pymupdf.open(str(pdf_path))
        pages = len(doc)
        if pages == 0:
            doc.close()
            return False, "PDF has 0 pages"
        sample_text = ""
        for i in range(min(2, pages)):
            sample_text += doc[i].get_text("text")
        doc.close()
    except Exception as exc:
        return False, f"PyMuPDF failed to open PDF: {exc}"

    sample_norm = " ".join(sample_text.split())
    for marker in ERROR_MARKERS:
        if marker.lower() in sample_norm.lower():
            return False, f"Captured error page marker '{marker}'"

    preview = sample_norm[:55] if sample_norm else "[scanned/image-only PDF]"
    return True, f"OK ({pages}p, {size:,}B) | {preview}"


def print_webpage_to_pdf(
    url: str,
    out_path: Path,
    browser_path: Optional[str] = None,
    virtual_time_budget: int = 15000,
    timeout: int = 45,
    no_header_footer: bool = False,
) -> Tuple[bool, str]:
    """Print an authoritative live webpage directly to PDF via isolated headless Chrome/Edge."""
    browser = find_browser(browser_path)
    out_path = out_path.resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if out_path.exists():
        out_path.unlink()

    tmp_profile = tempfile.mkdtemp(prefix="legal_src_chrome_")
    try:
        cmd = [
            browser,
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-extensions",
            "--no-proxy-server",
            "--ignore-certificate-errors",
            (
                "--disable-features="
                "HttpsUpgrades,"
                "HttpsFirstBalancedModeAutoEnable,"
                "HttpsFirstModeV2ForEngagedSites,"
                "HttpsFirstModeV2ForTypicallySecureUsers"
            ),
            f"--user-data-dir={tmp_profile}",
            f"--virtual-time-budget={virtual_time_budget}",
            f"--print-to-pdf={out_path}",
        ]
        if no_header_footer:
            cmd.append("--no-pdf-header-footer")
        cmd.append(url)

        proc = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
            check=False,
        )
        ok, detail = inspect_pdf_quality(out_path)
        if not ok:
            stderr_tail = proc.stderr.decode("utf-8", errors="ignore")[-240:].strip()
            return False, f"{detail} (rc={proc.returncode}; stderr={stderr_tail})"
        return True, detail
    except subprocess.TimeoutExpired:
        return False, f"Timed out after {timeout}s printing {url}"
    finally:
        shutil.rmtree(tmp_profile, ignore_errors=True)


def download_binary(
    url: str,
    out_path: Path,
    referer: Optional[str] = None,
    timeout: int = 60,
    min_bytes: int = 2048,
) -> Tuple[bool, str]:
    """Download an untouched official binary file (PDF/DOCX/DOC/XLSX) with magic-byte check."""
    out_path = out_path.resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    headers = {
        "User-Agent": DEFAULT_UA,
        "Accept": "application/pdf,application/octet-stream,*/*;q=0.8",
    }
    if referer:
        headers["Referer"] = referer

    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status = getattr(resp, "status", 200)
            if status != 200:
                return False, f"HTTP {status}"
            data = resp.read()
    except urllib.error.HTTPError as exc:
        return False, f"HTTP {exc.code}: {exc.reason}"
    except Exception as exc:
        return False, f"Download error: {exc}"

    if len(data) < min_bytes:
        return False, f"Downloaded payload too small ({len(data)} bytes)"

    ext = out_path.suffix.lower()
    expected_sigs = MAGIC_SIGNATURES.get(ext)
    if expected_sigs and not any(data.startswith(sig) for sig in expected_sigs):
        snippet = data[:120].decode("utf-8", errors="ignore").replace("\n", " ")
        return False, f"Magic-byte mismatch for {ext} (looks like HTML/text: {snippet!r})"

    with open(out_path, "wb") as f:
        f.write(data)

    if ext == ".pdf":
        return inspect_pdf_quality(out_path)
    return True, f"OK ({len(data):,}B raw {ext})"


def verify_directory(target_dir: Path) -> int:
    """Audit all archived primary source files in a folder (recursively)."""
    if not target_dir.is_dir():
        print(f"ERROR: Directory not found: {target_dir}", file=sys.stderr)
        return 2

    files = sorted(
        p for p in target_dir.rglob("*") if p.is_file() and p.suffix.lower() in MAGIC_SIGNATURES
    )
    if not files:
        print(f"WARNING: No PDF/DOCX/DOC/XLSX files found under {target_dir}")
        return 1

    failed = 0
    print(f"Auditing {len(files)} primary source file(s) under: {target_dir}\n")
    for p in files:
        rel = p.relative_to(target_dir)
        ext = p.suffix.lower()
        if ext == ".pdf":
            ok, msg = inspect_pdf_quality(p)
        else:
            size = p.stat().st_size
            with open(p, "rb") as f:
                head = f.read(16)
            sigs = MAGIC_SIGNATURES[ext]
            ok = size >= 2048 and any(head.startswith(s) for s in sigs)
            msg = f"OK ({size:,}B)" if ok else f"Invalid {ext} binary ({size}B, head={head[:8]!r})"
        tag = "PASS" if ok else "FAIL"
        if not ok:
            failed += 1
        print(f"[{tag}] {rel} -> {msg}")

    print(f"\nSummary: {len(files) - failed}/{len(files)} passed, {failed} failed.")
    return 0 if failed == 0 else 1


def run_batch(manifest_path: Path, browser_path: Optional[str] = None) -> int:
    """
    Manifest JSON schema (list of objects):
    [
      {"mode": "print", "url": "https://...", "out": "05_.../01.pdf", "virtual_time_budget": 15000},
      {"mode": "download", "url": "https://...", "out": "06_.../raw.pdf", "referer": "https://..."}
    ]
    """
    with open(manifest_path, "r", encoding="utf-8") as f:
        jobs = json.load(f)
    base_dir = manifest_path.parent
    failed = 0
    for idx, job in enumerate(jobs, 1):
        mode = job.get("mode", "print")
        url = job["url"]
        out = Path(job["out"])
        if not out.is_absolute():
            out = base_dir / out
        if mode == "print":
            ok, msg = print_webpage_to_pdf(
                url=url,
                out_path=out,
                browser_path=browser_path,
                virtual_time_budget=int(job.get("virtual_time_budget", 15000)),
                timeout=int(job.get("timeout", 45)),
                no_header_footer=bool(job.get("no_header_footer", False)),
            )
        elif mode == "download":
            ok, msg = download_binary(
                url=url,
                out_path=out,
                referer=job.get("referer"),
                timeout=int(job.get("timeout", 60)),
            )
        else:
            ok, msg = False, f"Unknown mode: {mode}"
        tag = "PASS" if ok else "FAIL"
        if not ok:
            failed += 1
        print(f"[{idx:02d}/{len(jobs):02d}] [{tag}] {out.name} -> {msg}")

    print(f"\nBatch finished: {len(jobs) - failed}/{len(jobs)} succeeded, {failed} failed.")
    return 0 if failed == 0 else 1


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Fetch and verify authoritative legal primary sources (native browser PDF or raw official binaries)."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_print = sub.add_parser("print", help="Native headless Chrome/Edge webpage-to-PDF print")
    p_print.add_argument("--url", required=True, help="Authoritative official webpage URL")
    p_print.add_argument("--out", required=True, help="Output PDF path")
    p_print.add_argument("--browser", default=None, help="Optional explicit path to chrome/msedge")
    p_print.add_argument("--virtual-time-budget", type=int, default=15000, help="JS render budget in ms (default 15000)")
    p_print.add_argument("--timeout", type=int, default=45, help="Subprocess timeout in seconds (default 45)")
    p_print.add_argument("--no-header-footer", action="store_true", help="Omit native browser URL/date header & footer (not recommended)")

    p_dl = sub.add_parser("download", help="Download raw official binary (PDF/DOCX/DOC/XLSX)")
    p_dl.add_argument("--url", required=True, help="Direct official file URL")
    p_dl.add_argument("--out", required=True, help="Output file path")
    p_dl.add_argument("--referer", default=None, help="Optional HTTP Referer header")
    p_dl.add_argument("--timeout", type=int, default=60, help="Request timeout in seconds (default 60)")

    p_batch = sub.add_parser("batch", help="Run a JSON manifest of print/download jobs")
    p_batch.add_argument("--manifest", required=True, help="Path to JSON manifest file")
    p_batch.add_argument("--browser", default=None, help="Optional explicit path to chrome/msedge")

    p_ver = sub.add_parser("verify", help="Verify all archived primary sources in a directory")
    p_ver.add_argument("--dir", required=True, help="Archive directory to verify recursively")

    args = parser.parse_args()
    if args.command == "print":
        ok, msg = print_webpage_to_pdf(
            url=args.url,
            out_path=Path(args.out),
            browser_path=args.browser,
            virtual_time_budget=args.virtual_time_budget,
            timeout=args.timeout,
            no_header_footer=args.no_header_footer,
        )
        print(f"[{'PASS' if ok else 'FAIL'}] {args.out} -> {msg}")
        return 0 if ok else 1
    elif args.command == "download":
        ok, msg = download_binary(
            url=args.url,
            out_path=Path(args.out),
            referer=args.referer,
            timeout=args.timeout,
        )
        print(f"[{'PASS' if ok else 'FAIL'}] {args.out} -> {msg}")
        return 0 if ok else 1
    elif args.command == "batch":
        return run_batch(Path(args.manifest), browser_path=args.browser)
    elif args.command == "verify":
        return verify_directory(Path(args.dir))
    return 2


if __name__ == "__main__":
    sys.exit(main())
