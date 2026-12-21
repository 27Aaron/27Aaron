import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch

from update_wakatime import (
    extract_total_time,
    fetch_wakatime_all_time,
    format_hours_only,
    render_coding_svg,
    write_coding_badges,
)


class FakeResponse:
    def __init__(self, status: int, payload: dict):
        self.status = status
        self._body = json.dumps(payload).encode()

    def read(self) -> bytes:
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


class UpdateWakaTimeTests(unittest.TestCase):
    def test_format_hours_only(self):
        self.assertEqual(format_hours_only("1,234 hrs 56 mins"), "1,234 hrs")
        self.assertEqual(format_hours_only("1 hr 1 min"), "1 hr")
        self.assertEqual(format_hours_only("500 hrs"), "500 hrs")
        self.assertEqual(format_hours_only("45 mins"), "45 mins")

    def test_extract_total_time(self):
        stats = {
            "data": {
                "human_readable_total": "1,210 hrs 12 mins",
                "human_readable_total_including_other_language": "1,234 hrs 56 mins",
            }
        }
        self.assertEqual(extract_total_time(stats), "1,234 hrs")

    def test_extract_total_time_missing_raises(self):
        with self.assertRaises(ValueError):
            extract_total_time({"data": {}})

    def test_render_coding_svg_dark_and_light(self):
        dark_svg = render_coding_svg("2,358 hrs", theme="dark")
        light_svg = render_coding_svg("2,358 hrs", theme="light")

        dark_root = ET.fromstring(dark_svg)
        light_root = ET.fromstring(light_svg)

        self.assertEqual(dark_root.attrib["aria-label"], "Coding: 2,358 hrs")
        self.assertEqual(light_root.attrib["aria-label"], "Coding: 2,358 hrs")
        self.assertIn('fill="#1B1B1D"', dark_svg)
        self.assertIn('fill="#F29A94"', dark_svg)
        self.assertIn('fill="#333333" text-anchor="middle">2,358 hrs</text>', dark_svg)
        self.assertIn('fill="#ffffff" stroke="#d4d4d8"', light_svg)
        self.assertIn('fill="#CE514F"', light_svg)
        self.assertIn('fill="#333333"', light_svg)
        self.assertIn('fill="#ffffff" text-anchor="middle">2,358 hrs</text>', light_svg)

    def test_render_coding_svg_scales_width_for_longer_values(self):
        short_root = ET.fromstring(render_coding_svg("9 hrs", theme="dark"))
        long_root = ET.fromstring(render_coding_svg("12,345 hrs", theme="dark"))
        self.assertLess(int(short_root.attrib["width"]), int(long_root.attrib["width"]))

    def test_render_coding_svg_invalid_theme_raises(self):
        with self.assertRaises(ValueError):
            render_coding_svg("100 hrs", theme="sepia")

    def test_write_coding_badges_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            dark = Path(tmp) / "coding-dark.svg"
            light = Path(tmp) / "coding-light.svg"

            self.assertTrue(
                write_coding_badges("2,358 hrs", dark_path=dark, light_path=light)
            )
            self.assertFalse(
                write_coding_badges("2,358 hrs", dark_path=dark, light_path=light)
            )
            self.assertTrue(
                write_coding_badges("2,360 hrs", dark_path=dark, light_path=light)
            )
            self.assertIn("2,360 hrs", dark.read_text(encoding="utf-8"))
            self.assertIn("2,360 hrs", light.read_text(encoding="utf-8"))

    def test_fetch_retries_on_pending_202(self):
        responses = iter(
            [
                FakeResponse(202, {"data": {"status": "pending_update"}}),
                FakeResponse(
                    200,
                    {
                        "data": {
                            "human_readable_total_including_other_language": "1,234 hrs 56 mins"
                        }
                    },
                ),
            ]
        )

        with patch("urllib.request.urlopen", side_effect=lambda *_, **__: next(responses)):
            payload = fetch_wakatime_all_time("test-key", retries=2, retry_delay=0)

        self.assertEqual(extract_total_time(payload), "1,234 hrs")

    def test_fetch_retries_when_stale_even_with_cached_total(self):
        responses = iter(
            [
                FakeResponse(
                    202,
                    {
                        "data": {
                            "is_up_to_date": False,
                            "percent_calculated": 40,
                            "human_readable_total_including_other_language": "2,332 hrs 10 mins",
                        }
                    },
                ),
                FakeResponse(
                    200,
                    {
                        "data": {
                            "is_up_to_date": False,
                            "percent_calculated": 80,
                            "human_readable_total_including_other_language": "2,332 hrs 10 mins",
                        }
                    },
                ),
                FakeResponse(
                    200,
                    {
                        "data": {
                            "is_up_to_date": True,
                            "percent_calculated": 100,
                            "human_readable_total_including_other_language": "2,347 hrs 5 mins",
                        }
                    },
                ),
            ]
        )

        with patch("urllib.request.urlopen", side_effect=lambda *_, **__: next(responses)):
            payload = fetch_wakatime_all_time("test-key", retries=3, retry_delay=0)

        self.assertEqual(extract_total_time(payload), "2,347 hrs")

    def test_fetch_falls_back_to_cached_total_after_max_retries(self):
        responses = iter(
            [
                FakeResponse(
                    202,
                    {
                        "data": {
                            "is_up_to_date": False,
                            "human_readable_total_including_other_language": "2,347 hrs 5 mins",
                        }
                    },
                ),
                FakeResponse(
                    202,
                    {
                        "data": {
                            "is_up_to_date": False,
                            "human_readable_total_including_other_language": "2,347 hrs 5 mins",
                        }
                    },
                ),
            ]
        )

        with patch("urllib.request.urlopen", side_effect=lambda *_, **__: next(responses)):
            payload = fetch_wakatime_all_time("test-key", retries=2, retry_delay=0)

        self.assertEqual(extract_total_time(payload), "2,347 hrs")

    def test_fetch_raises_when_pending_without_total_after_max_retries(self):
        responses = iter(
            [
                FakeResponse(202, {"data": {"status": "pending_update"}}),
                FakeResponse(202, {"data": {"status": "pending_update"}}),
            ]
        )

        with patch("urllib.request.urlopen", side_effect=lambda *_, **__: next(responses)):
            with self.assertRaises(RuntimeError):
                fetch_wakatime_all_time("test-key", retries=2, retry_delay=0)


if __name__ == "__main__":
    unittest.main()
