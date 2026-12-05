#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""回归测试：python tests/run_tests.py

覆盖原版出过问题的场景：BOM + CRLF、复杂 YAML（引号/列表/折叠块）、无 YAML、
脚注与公式不丢失、custom-style、子目录图片 + 从其他目录调用、缺空行的表、无表头表、
colspan+rowspan 组合、嵌套表、```html 代码块、HTML 注释、中文文件名、
重复 tcPr/pPr、schema 顺序、后处理幂等、反斜杠路径的 reference.docx、lint 报错。

另覆盖 Jinja2 渲染、finalize 钩子、以及（若找到 pandoc）render_and_build 冒烟。
渲染 / finalize 单元测试不依赖 pandoc，始终运行。构建类测试在找不到 pandoc 时跳过。
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCRIPTS = ROOT / "scripts"
FIX = HERE / "fixtures"
EX_JINJA = ROOT / "examples" / "jinja"
sys.path.insert(0, str(SCRIPTS))

from docx_layout import apply_layout  # noqa: E402
from finalize import run_finalize  # noqa: E402
from inspect_docx import inspect  # noqa: E402
from lint_md import lint_file  # noqa: E402
from render_md import render_template  # noqa: E402


def find_pandoc() -> str | None:
    candidates: list[str] = []
    explicit = os.environ.get("PANDOC")
    if explicit:
        candidates.append(explicit)
    candidates.append("/home/box/.local/bin/pandoc")
    which = shutil.which("pandoc")
    if which:
        candidates.append(which)
    seen: set[str] = set()
    for c in candidates:
        if c in seen:
            continue
        seen.add(c)
        p = Path(c)
        if p.is_file() and os.access(p, os.X_OK):
            return str(p)
    return None


PANDOC = find_pandoc()


def run_build(src: Path, out: Path, *extra: str, cwd: Path | None = None):
    cmd = [sys.executable, str(SCRIPTS / "build.py"), str(src), "-o", str(out), *extra]
    if PANDOC and not any(a == "--pandoc" or a.startswith("--pandoc=") for a in extra):
        cmd += ["--pandoc", PANDOC]
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", cwd=str(cwd or HERE))


def doc_xml(p: Path) -> str:
    return zipfile.ZipFile(p).read("word/document.xml").decode("utf-8")


def settings_xml(p: Path) -> str:
    return zipfile.ZipFile(p).read("word/settings.xml").decode("utf-8")


def header_texts(p: Path) -> list[str]:
    from ooxml import Docx, text_of, w
    doc = Docx(p)
    out = []
    for name in doc.parts:
        n = name.replace("\\", "/")
        if n.startswith("word/header") and n.endswith(".xml"):
            part = doc.xml(name)
            if part is not None:
                out.append("".join(text_of(el) for el in part.root.iter(w("p"))))
    return out


@unittest.skipUnless(PANDOC, "pandoc not found; skipped existing build tests")
class BuildTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="phd-test-"))
        # 中文文件名 + BOM + CRLF 版本的 edge.md，放在另一个目录（图片相对源文件解析）
        src_dir = cls.tmp / "源文件"
        src_dir.mkdir()
        shutil.copytree(FIX / "img", src_dir / "img")
        text = (FIX / "edge.md").read_text(encoding="utf-8")
        (src_dir / "边界用例.md").write_bytes(
            b"\xef\xbb\xbf" + text.replace("\n", "\r\n").encode("utf-8"))
        cls.edge_src = src_dir / "边界用例.md"
        cls.edge_out = cls.tmp / "输出" / "边界用例.docx"
        cls.edge_run = run_build(cls.edge_src, cls.edge_out, cwd=cls.tmp)
        cls.rep = inspect(cls.edge_out) if cls.edge_out.exists() else None

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_edge_build_ok(self):
        self.assertEqual(self.edge_run.returncode, 0,
                         self.edge_run.stdout + self.edge_run.stderr)
        self.assertEqual(self.rep["errors"], [])
        self.assertEqual(self.rep["warnings"], [])
        self.assertTrue(self.edge_out.with_suffix(".html").exists())
        leftovers = [p.name for p in self.edge_out.parent.iterdir() if p.name.startswith(".build-")]
        self.assertEqual(leftovers, [])
        self.assertNotIn("[2b]", self.edge_run.stdout)

    def test_footnote_and_math_survive(self):
        self.assertEqual(self.rep["footnotes"], 1)
        self.assertGreaterEqual(self.rep["equations"], 2)

    def test_metadata(self):
        from ooxml import Docx, text_of, w
        root = Docx(self.edge_out).xml("word/document.xml").root
        x = "\n".join(text_of(p) for p in root.iter(w("p")))
        for s in ("边界用例：冒号「：」与", "引号", "张三", "李四", "YAML 单引号", "折叠摘要"):
            self.assertIn(s, x)

    def test_custom_style_and_image(self):
        x = doc_xml(self.edge_out)
        self.assertIn('w:val="Quote-Block"', x)
        self.assertIn('w:val="Term"', x)
        names = zipfile.ZipFile(self.edge_out).namelist()
        self.assertTrue(any(n.startswith("word/media/") for n in names), names)

    def test_tables(self):
        tbls = self.rep["tables"]
        # 管道表、恢复的缺空行表、无表头表、合并表、嵌套内表
        self.assertEqual(len(tbls), 5, tbls)
        self.assertNotIn("这是代码", "".join(str(t) for t in tbls))
        no_head = [t for t in tbls if t["headerRows"] == 0]
        self.assertTrue(no_head, "无表头表不应被染灰")
        for t in tbls:
            if t["headerRows"]:
                self.assertTrue(t["headerGray"], t)
                self.assertTrue(t["headerCentered"], t)
        merged = max(tbls, key=lambda t: t["gridSpan"] + t["vMergeRestart"])
        self.assertGreaterEqual(merged["gridSpan"], 3)
        self.assertGreaterEqual(merged["vMergeRestart"], 2)
        x = doc_xml(self.edge_out)
        self.assertIn("**公司", x)
        self.assertIn("y &amp; z", x)

    def test_layout(self):
        self.assertEqual(self.rep["sections"], ["center", "top"])
        self.assertTrue(self.rep["toc"])
        x = doc_xml(self.edge_out)
        self.assertIn('<w:pageBreakBefore w:val="0"', x)

    def test_idempotent(self):
        copy = self.tmp / "again.docx"
        shutil.copy(self.edge_out, copy)
        apply_layout(copy)
        rep = inspect(copy)
        self.assertEqual(rep["sections"], self.rep["sections"])
        self.assertEqual(rep["pageBreakBefore"], self.rep["pageBreakBefore"])
        self.assertEqual(rep["errors"], [])

    def test_plain_no_yaml_no_toc(self):
        out = self.tmp / "plain.docx"
        r = run_build(FIX / "plain.md", out, "--no-toc", "--no-html")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        rep = inspect(out)
        self.assertEqual(rep["errors"], [])
        self.assertEqual(len(rep["sections"]), 1)
        self.assertFalse(out.with_suffix(".html").exists())

    def test_no_cover_center(self):
        out = self.tmp / "nocenter.docx"
        r = run_build(ROOT / "examples" / "sample.md", out, "--no-cover-center", "--no-html")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        rep = inspect(out)
        self.assertEqual(len(rep["sections"]), 2)
        self.assertNotIn("center", rep["sections"])

    def test_backslash_reference_is_repaired(self):
        bad = self.tmp / "bad-ref.docx"
        with zipfile.ZipFile(ROOT / "reference.docx") as zin, \
                zipfile.ZipFile(bad, "w", zipfile.ZIP_DEFLATED) as zout:
            for n in zin.namelist():
                zout.writestr(n.replace("/", "\\"), zin.read(n))
        out = self.tmp / "badref.docx"
        r = run_build(ROOT / "examples" / "sample.md", out, "--reference-doc", str(bad), "--no-html")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("反斜杠", r.stdout)
        x = doc_xml(out)
        self.assertIn('w:val="a6"', x)  # 用上了模板里的 Title 样式 id，而不是 pandoc 默认

    def test_lint_blocks_bad_table(self):
        out = self.tmp / "bad.docx"
        r = run_build(FIX / "bad.md", out, "--no-html")
        self.assertNotEqual(r.returncode, 0)
        self.assertFalse(out.exists())
        issues, tables = lint_file(FIX / "bad.md")
        msgs = "\n".join(str(i) for i in issues)
        self.assertIn("占 2 列", msgs)
        self.assertIn("rowspan=3 越出", msgs)
        self.assertIn("colspan=\"abc\"", msgs)
        self.assertIn("结构化对照如下", msgs)

    def test_lint_edge_warnings(self):
        issues, tables = lint_file(FIX / "edge.md")
        self.assertEqual([i for i in issues if i.level == "ERROR"], [])
        msgs = "\n".join(str(i) for i in issues)
        self.assertIn("前一行不是空行", msgs)
        self.assertIn("```html", msgs)
        self.assertEqual(len(tables), 3)  # 代码块与注释里的表不计


class RenderMdTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="phd-render-"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_example_template_yaml_substrings(self):
        out = self.tmp / "memo.md"
        text = render_template(EX_JINJA / "memo.md.j2", [EX_JINJA / "data.yaml"], out)
        self.assertTrue(out.is_file())
        self.assertEqual(out.read_text(encoding="utf-8"), text)
        for s in (
            "示例备忘录：事项对照",
            "格式转换演示",
            "2026年11月13日",
            "# 事项对照",
            "本文对照各事项的要点如下",
            "<thead>",
            "<th>事项</th>",
            "备案材料",
            "出资安排",
            "&lt;tag&gt;",
            "&amp;",
        ):
            self.assertIn(s, text)
        self.assertNotIn("结构化对照如下", text)
        self.assertNotIn("<tag>", text)
        # blank lines around the table
        self.assertRegex(text, r"\n\n<table")
        self.assertRegex(text, r"</table>\n")

    def test_missing_variable_raises(self):
        tpl = self.tmp / "miss.md.j2"
        tpl.write_text("# {{ missing_name }}\n", encoding="utf-8")
        data = self.tmp / "empty.yaml"
        data.write_text("{}\n", encoding="utf-8")
        with self.assertRaises(Exception) as cm:
            render_template(tpl, [data], self.tmp / "out.md", strict=True)
        self.assertIn("missing_name", str(cm.exception))

    def test_missing_variable_cli_nonzero(self):
        tpl = self.tmp / "miss.md.j2"
        tpl.write_text("Hello {{ nope }}\n", encoding="utf-8")
        r = subprocess.run(
            [sys.executable, str(SCRIPTS / "render_md.py"), str(tpl),
             "-o", str(self.tmp / "x.md")],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("nope", r.stderr)

    def test_cell_escape(self):
        tpl = self.tmp / "esc.md.j2"
        tpl.write_text("<td>{{ note|e }}</td><td>{{ note|cell }}</td>\n", encoding="utf-8")
        data = self.tmp / "d.yaml"
        data.write_text('note: "a <b> & c"\n', encoding="utf-8")
        text = render_template(tpl, [data], self.tmp / "out.md")
        self.assertIn("a &lt;b&gt; &amp; c", text)
        self.assertNotIn("<b>", text)
        self.assertEqual(text.count("&lt;b&gt;"), 2)

    def test_later_data_overrides(self):
        tpl = self.tmp / "t.md.j2"
        tpl.write_text("{{ title }}|{{ n }}\n", encoding="utf-8")
        a = self.tmp / "a.yaml"
        a.write_text("title: one\nn: 1\n", encoding="utf-8")
        b = self.tmp / "b.json"
        b.write_text('{"title": "two"}\n', encoding="utf-8")
        text = render_template(tpl, [a, b], self.tmp / "out.md")
        self.assertEqual(text.strip(), "two|1")


class FinalizeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="phd-fin-"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_no_hook_is_noop(self):
        src = ROOT / "examples" / "sample.docx"
        copy = self.tmp / "noop.docx"
        shutil.copy(src, copy)
        before = copy.read_bytes()
        rep = run_finalize(copy, None)
        self.assertEqual(rep, {"skipped": True})
        self.assertEqual(copy.read_bytes(), before)

    def test_hook_writes_marker(self):
        src = ROOT / "examples" / "sample.docx"
        copy = self.tmp / "marked.docx"
        shutil.copy(src, copy)
        hook = FIX / "mark_finalize.py"
        rep = run_finalize(copy, hook, {"marker_extra": "unit"})
        self.assertTrue(rep.get("after_layout"))
        xml = settings_xml(copy)
        self.assertIn("phd-finalize-marker", xml)
        self.assertIn("after_layout=yes", xml)
        self.assertIn("extra=unit", xml)
        # idempotent: second run does not duplicate the docVar
        run_finalize(copy, hook, {"marker_extra": "unit"})
        self.assertEqual(settings_xml(copy).count("phd-finalize-marker"), 1)

    def test_header_hook_noop_without_text(self):
        src = ROOT / "examples" / "sample.docx"
        copy = self.tmp / "hdr.docx"
        shutil.copy(src, copy)
        before = header_texts(copy)
        rep = run_finalize(copy, EX_JINJA / "finalize_header.py", {})
        self.assertTrue(rep.get("skipped"))
        self.assertEqual(header_texts(copy), before)

    def test_header_hook_idempotent(self):
        src = ROOT / "examples" / "sample.docx"
        copy = self.tmp / "hdr.docx"
        shutil.copy(src, copy)
        hook = EX_JINJA / "finalize_header.py"
        r1 = run_finalize(copy, hook, {"header_text": "示例页眉"})
        self.assertGreaterEqual(r1.get("updated", 0), 1)
        texts = header_texts(copy)
        self.assertTrue(all("示例页眉" in t for t in texts), texts)
        self.assertFalse(any("示例页眉示例页眉" in t for t in texts), texts)
        r2 = run_finalize(copy, hook, {"header_text": "示例页眉"})
        self.assertEqual(r2.get("updated"), r1.get("updated"))
        self.assertEqual(header_texts(copy), texts)

    @unittest.skipUnless(PANDOC, "pandoc not found; skip finalize-via-build test")
    def test_hook_invoked_after_layout_via_build(self):
        out = self.tmp / "after.docx"
        hook = FIX / "mark_finalize.py"
        r = run_build(ROOT / "examples" / "sample.md", out, "--no-html",
                      "--finalize", str(hook))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("[2b] Python 微调", r.stdout)
        xml = settings_xml(out)
        self.assertIn("phd-finalize-marker", xml)
        self.assertIn("after_layout=yes", xml)
        rep = inspect(out)
        self.assertEqual(rep["errors"], [])
        headed = [t for t in rep["tables"] if t["headerRows"]]
        self.assertTrue(headed)
        for t in headed:
            self.assertTrue(t["headerGray"], t)
            self.assertTrue(t["headerCentered"], t)


class RenderAndBuildSmoke(unittest.TestCase):
    @unittest.skipUnless(PANDOC, "pandoc not found; skip render_and_build smoke test")
    def test_example_memo_smoke(self):
        tmp = Path(tempfile.mkdtemp(prefix="phd-rab-"))
        try:
            out = tmp / "memo.docx"
            cmd = [
                sys.executable, str(SCRIPTS / "render_and_build.py"),
                str(EX_JINJA / "memo.md.j2"),
                "-d", str(EX_JINJA / "data.yaml"),
                "-o", str(out),
                "--finalize", str(EX_JINJA / "finalize_header.py"),
                "--no-html",
                "--pandoc", PANDOC,
            ]
            r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                               errors="replace", cwd=str(ROOT))
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertTrue(out.is_file())
            review = out.with_suffix(".md")
            self.assertTrue(review.is_file(), "rendered markdown should sit next to the docx")
            md = review.read_text(encoding="utf-8")
            self.assertIn("&lt;tag&gt;", md)
            self.assertIn("[2b] Python 微调", r.stdout)
            rep = inspect(out)
            self.assertEqual(rep["errors"], [])
            headed = [t for t in rep["tables"] if t["headerRows"]]
            self.assertTrue(headed, rep)
            for t in headed:
                self.assertTrue(t["headerGray"], t)
                self.assertTrue(t["headerCentered"], t)
            texts = header_texts(out)
            self.assertTrue(any("示例备忘录（内部稿）" in t for t in texts), texts)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    if not PANDOC:
        print(
            "NOTE: pandoc not found at /home/box/.local/bin/pandoc or on PATH; "
            "skipping build/smoke tests. Unit tests for render/finalize will still run.",
            file=sys.stderr,
            flush=True,
        )
    unittest.main(verbosity=2)
