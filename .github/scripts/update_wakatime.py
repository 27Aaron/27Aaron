from __future__ import annotations

import base64
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request


START_MARKER = "<!-- waka-coding-start -->"
END_MARKER = "<!-- waka-coding-end -->"
WAKATIME_ALL_TIME_URL = "https://wakatime.com/api/v1/users/current/stats/all_time"
BADGE_LABEL = "Coding"
BADGE_COLOR = "97ca00"
USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)


def encode_shields_segment(value: str) -> str:
    escaped = value.replace("-", "--").replace("_", "__")
    return urllib.parse.quote(escaped, safe="")


def format_hours_only(human_readable: str) -> str:
    text = human_readable.strip()
    match = re.match(r"^([\d,]+\s+hrs?)\b", text)
    return match.group(1) if match else text


def extract_total_time(stats: dict) -> str:
    data = stats.get("data")
    if not isinstance(data, dict):
        raise ValueError("WakaTime response missing data object")

    total = data.get("human_readable_total_including_other_language")
    if not isinstance(total, str) or not total.strip():
        raise ValueError(
            "WakaTime response missing human_readable_total_including_other_language"
        )
    return format_hours_only(total)


def build_coding_badge(total_time: str) -> str:
    encoded_label = encode_shields_segment(BADGE_LABEL)
    encoded_time = encode_shields_segment(total_time)
    url = (
        f"https://img.shields.io/badge/"
        f"{encoded_label}-{encoded_time}-{BADGE_COLOR}?style=flat"
    )
    return f'<img align="right" alt="{BADGE_LABEL}" src="{url}" />'


def replace_badge(readme: str, badge: str) -> str:
    start = readme.find(START_MARKER)
    end = readme.find(END_MARKER)
    if start == -1 or end == -1 or end < start:
        raise ValueError("README missing waka-coding markers")

    return f"{readme[: start + len(START_MARKER)]}{badge}{readme[end:]}"


def fetch_wakatime_all_time(
    api_key: str | None,
    *,
    retries: int = 3,
    retry_delay: float = 5.0,
) -> dict:
    if not api_key or not api_key.strip():
        raise ValueError("WAKATIME_API_KEY is required")

    api_key = api_key.strip()
    basic_token = base64.b64encode(api_key.encode()).decode()
    auth_headers = (f"Basic {basic_token}", f"Bearer {api_key}")

    for attempt in range(retries):
        last_auth_error: Exception | None = None
        for auth in auth_headers:
            request = urllib.request.Request(
                WAKATIME_ALL_TIME_URL,
                headers={
                    "Accept": "application/json",
                    "Authorization": auth,
                    "User-Agent": USER_AGENT,
                },
            )
            try:
                with urllib.request.urlopen(request, timeout=30) as response:
                    payload = json.loads(response.read().decode())
                    if (
                        response.status == 202
                        and attempt + 1 < retries
                        and not (
                            isinstance(payload.get("data"), dict)
                            and payload["data"].get(
                                "human_readable_total_including_other_language"
                            )
                        )
                    ):
                        time.sleep(retry_delay)
                        break
                    return payload
            except urllib.error.HTTPError as error:
                if error.code != 401:
                    raise
                last_auth_error = error
        else:
            assert last_auth_error is not None
            raise last_auth_error

    raise RuntimeError("WakaTime stats remained pending after retries")


def main() -> None:
    readme_path = os.environ.get("README", "README.md")
    stats = fetch_wakatime_all_time(os.environ.get("WAKATIME_API_KEY"))
    total_time = extract_total_time(stats)
    badge = build_coding_badge(total_time)

    with open(readme_path, encoding="utf-8") as f:
        readme = f.read()

    updated = replace_badge(readme, badge)
    if updated != readme:
        with open(readme_path, "w", encoding="utf-8") as f:
            f.write(updated)


if __name__ == "__main__":
    main()
