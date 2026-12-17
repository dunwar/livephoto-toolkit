"""Headless tests for the desktop GUI helpers (no tkinter, no display)."""

import os
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from livephoto_toolkit import gui  # noqa: E402

UUID_A = "11111111-2222-3333-4444-555555555555"


def make_mov(identifier=UUID_A):
    ftyp = (20).to_bytes(4, "big") + b"ftyp" + b"qt  " + (0).to_bytes(4, "big") + b"qt  "
    meta = b"com.apple.quicktime.content.identifier\x00" + identifier.encode()
    return ftyp + meta


def make_heic(identifier=UUID_A):
    ftyp = (24).to_bytes(4, "big") + b"ftyp" + b"heic" + (0).to_bytes(4, "big") + b"heic" + b"mif1"
    return ftyp + b"ContentIdentifier\x00" + identifier.encode()


class TestGuiHelpers(unittest.TestCase):
    def test_run_inspect_package(self):
        with tempfile.TemporaryDirectory() as tmp:
            pkg = os.path.join(tmp, "IMG_0001.livp")
            with zipfile.ZipFile(pkg, "w") as zf:
                zf.writestr("IMG_0001.HEIC", make_heic())
                zf.writestr("IMG_0001.MOV", make_mov())
            text = gui.run_inspect([pkg])
            self.assertIn("Live Photo package", text)
            self.assertIn("content identifiers match", text)
            self.assertIn("=> OK", text)
            self.assertIn('"kind": "live-photo-package"', gui.inspect_json([pkg]))

    def test_run_inspect_missing_and_empty(self):
        self.assertIn("PROBLEMS FOUND", gui.run_inspect(["/nope/IMG_0001.livp"]))
        with self.assertRaises(ValueError):
            gui.run_inspect([])

    def test_run_check_pair(self):
        with tempfile.TemporaryDirectory() as tmp:
            still = os.path.join(tmp, "IMG_0001.HEIC")
            video = os.path.join(tmp, "IMG_0001.MOV")
            with open(still, "wb") as fh:
                fh.write(make_heic())
            with open(video, "wb") as fh:
                fh.write(make_mov())
            text = gui.run_check_pair(still, video)
            self.assertIn("filename stems match: True", text)
            self.assertIn("content identifiers match: True", text)
            self.assertIn("=> OK", text)
            with self.assertRaises(ValueError):
                gui.run_check_pair(still, "")
            with self.assertRaises(ValueError):
                gui.run_check_pair(still, os.path.join(tmp, "nope.MOV"))

    def test_self_test_and_disclosure_links(self):
        self.assertIn("self-test OK", gui.self_test())
        self.assertEqual(gui.CONVERTER_URL, "https://livephotopro.com/")
        self.assertEqual(
            gui.COMPATIBILITY_URL, "https://livephotopro.com/compatibility"
        )
        self.assertIn("LivePhotoPro", gui.DISCLOSURE)


if __name__ == "__main__":
    unittest.main()
