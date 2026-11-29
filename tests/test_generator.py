#!/usr/bin/env python3
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from generator import find_chromium, main, render_html_to_pdf, resolve_binary, SAMPLE_DECK_HTML

class TestDeckGenerator(unittest.TestCase):
    def test_sample_deck_html_structure(self):
        self.assertIn("<!DOCTYPE html>", SAMPLE_DECK_HTML)
        self.assertIn(".slide", SAMPLE_DECK_HTML)
        self.assertIn("Executive Strategic Deck", SAMPLE_DECK_HTML)
        self.assertIn("1920px 1080px", SAMPLE_DECK_HTML)

    def test_find_chromium_returns_path_or_command(self):
        binary = find_chromium()
        self.assertIsInstance(binary, str)
        self.assertTrue(len(binary) > 0)

    @patch("shutil.which")
    @patch("glob.glob")
    def test_find_chromium_fallback_path(self, mock_glob, mock_which):
        mock_glob.return_value = []
        mock_which.return_value = None
        # Should fallback to candidates or 'chrome'
        result = find_chromium()
        self.assertIsInstance(result, str)

    def test_scaffold_output_file(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            target = Path(tmpdir) / "deck.html"
            target.write_text(SAMPLE_DECK_HTML, encoding="utf-8")
            self.assertTrue(target.exists())
            self.assertGreater(target.stat().st_size, 500)

    def test_resolve_binary_rejects_missing_path(self):
        self.assertFalse(resolve_binary("/nonexistent/chrome"))
        self.assertFalse(resolve_binary(""))

    def test_resolve_binary_accepts_real_binary(self):
        self.assertTrue(resolve_binary(sys.executable))

    @patch("subprocess.run")
    def test_missing_chrome_fails_before_subprocess(self, mock_run):
        with tempfile.TemporaryDirectory() as tmpdir:
            html = Path(tmpdir) / "deck.html"
            html.write_text(SAMPLE_DECK_HTML, encoding="utf-8")
            ok = render_html_to_pdf(str(html), str(Path(tmpdir) / "out.pdf"), chrome_path="/nonexistent/chrome")
            self.assertFalse(ok)
            mock_run.assert_not_called()

    @patch("subprocess.run")
    def test_render_timeout_returns_false(self, mock_run):
        mock_run.side_effect = subprocess.TimeoutExpired(cmd="chrome", timeout=1)
        with tempfile.TemporaryDirectory() as tmpdir:
            html = Path(tmpdir) / "deck.html"
            html.write_text(SAMPLE_DECK_HTML, encoding="utf-8")
            ok = render_html_to_pdf(str(html), str(Path(tmpdir) / "out.pdf"), timeout=1)
            self.assertFalse(ok)

    def test_scaffold_refuses_overwrite_without_force(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            target = Path(tmpdir) / "deck.html"
            target.write_text("existing deck", encoding="utf-8")
            with patch.object(sys, "argv", ["generator.py", "--scaffold", str(target)]):
                with self.assertRaises(SystemExit) as ctx:
                    main()
            self.assertEqual(ctx.exception.code, 1)
            self.assertEqual(target.read_text(encoding="utf-8"), "existing deck")

    def test_scaffold_overwrites_with_force(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            target = Path(tmpdir) / "deck.html"
            target.write_text("existing deck", encoding="utf-8")
            with patch.object(sys, "argv", ["generator.py", "--scaffold", str(target), "--force"]):
                with self.assertRaises(SystemExit) as ctx:
                    main()
            self.assertEqual(ctx.exception.code, 0)
            self.assertIn("<!DOCTYPE html>", target.read_text(encoding="utf-8"))

    def test_scaffold_creates_missing_parent_directories(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            target = Path(tmpdir) / "decks" / "q1" / "deck.html"
            with patch.object(sys, "argv", ["generator.py", "--scaffold", str(target)]):
                with self.assertRaises(SystemExit) as ctx:
                    main()
            self.assertEqual(ctx.exception.code, 0)
            self.assertTrue(target.exists())

    def test_render_creates_missing_output_directory(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            html = Path(tmpdir) / "deck.html"
            html.write_text(SAMPLE_DECK_HTML, encoding="utf-8")
            out = Path(tmpdir) / "build" / "final" / "deck.pdf"
            with patch("subprocess.run") as mock_run:
                mock_run.return_value = subprocess.CompletedProcess(args=[], returncode=0, stdout="", stderr="")
                render_html_to_pdf(str(html), str(out), timeout=5)
            self.assertTrue(out.parent.is_dir())

    def test_timeout_must_be_positive(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            html = Path(tmpdir) / "deck.html"
            html.write_text(SAMPLE_DECK_HTML, encoding="utf-8")
            for bad in ("0", "-3"):
                with patch.object(sys, "argv", ["generator.py", str(html), "--timeout", bad]):
                    with self.assertRaises(SystemExit) as ctx:
                        main()
                self.assertEqual(ctx.exception.code, 2, bad)

    def test_version_flag_exits_zero(self):
        with patch.object(sys, "argv", ["generator.py", "--version"]):
            with self.assertRaises(SystemExit) as ctx:
                main()
        self.assertEqual(ctx.exception.code, 0)

if __name__ == "__main__":
    unittest.main()
