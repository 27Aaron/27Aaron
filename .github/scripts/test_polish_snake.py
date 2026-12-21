import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from polish_snake import REDUCED_MOTION_RULE, polish_files, polish_snake_svg


SAMPLE_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 20">'
    "<style>:root{--cb:transparent;--cs:#E4E4E7}</style>"
    '<rect width="12" height="12" />'
    "</svg>"
)


class PolishSnakeTests(unittest.TestCase):
    def test_polish_snake_svg_injects_reduced_motion_once(self):
        once = polish_snake_svg(SAMPLE_SVG)
        self.assertIn(f"<style>{REDUCED_MOTION_RULE}:root", once)
        ET.fromstring(once)

        twice = polish_snake_svg(once)
        self.assertEqual(once, twice)

    def test_polish_snake_svg_missing_style_raises(self):
        with self.assertRaises(ValueError):
            polish_snake_svg('<svg xmlns="http://www.w3.org/2000/svg"></svg>')

    def test_polish_files_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "snake.svg"
            p.write_text(SAMPLE_SVG, encoding="utf-8")
            self.assertTrue(polish_files((p,)))
            self.assertFalse(polish_files((p,)))
            self.assertIn(REDUCED_MOTION_RULE, p.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
