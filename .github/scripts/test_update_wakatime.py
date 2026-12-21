import json
import unittest
from unittest.mock import patch

from update_wakatime import (
    END_MARKER,
    START_MARKER,
    build_coding_badge,
    encode_shields_segment,
    extract_total_time,
    fetch_wakatime_all_time,
    format_hours_only,
    replace_badge,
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
    def test_encode_shields_segment(self):
        self.assertEqual(
            encode_shields_segment("1,234 hrs 56 mins"),
            "1%2C234%20hrs%2056%20mins",
        )
        self.assertEqual(
            encode_shields_segment("a-b_c"),
            "a--b__c",
        )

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

    def test_build_coding_badge(self):
        badge = build_coding_badge("1,234 hrs")
        self.assertEqual(
            badge,
            '<img alt="coding" '
            'src="https://img.shields.io/badge/coding-1%2C234%20hrs-97ca00?style=flat" />',
        )

    def test_replace_badge_inline_preserves_heading(self):
        readme = (
            '<p align="right">\n'
            '  <img align="left" width="180" height="25" src="hi.svg" />\n'
            '  <img alt="ViewCount" src="v.svg" />\n'
            f"  {START_MARKER}old{END_MARKER}\n"
            "</p>\n"
        )
        badge = build_coding_badge("1,234 hrs")
        updated = replace_badge(readme, badge)
        self.assertEqual(
            updated,
            '<p align="right">\n'
            '  <img align="left" width="180" height="25" src="hi.svg" />\n'
            '  <img alt="ViewCount" src="v.svg" />\n'
            f"  {START_MARKER}{badge}{END_MARKER}\n"
            "</p>\n",
        )

    def test_replace_badge_missing_markers_raises(self):
        with self.assertRaises(ValueError):
            replace_badge("### Hi", "badge")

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
