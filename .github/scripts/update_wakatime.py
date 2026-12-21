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
BADGE_LABEL = "coding"
BADGE_COLOR = "ee827c"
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
    return f'<img alt="{BADGE_LABEL}" src="{url}" />'


def replace_badge(readme: str, badge: str) -> str:
    start = readme.find(START_MARKER)
    end = readme.find(END_MARKER)
    if start == -1 or end == -1 or end < start:
        raise ValueError("README missing waka-coding markers")

    return f"{readme[: start + len(START_MARKER)]}{badge}{readme[end:]}"


def _has_total(payload: dict) -> bool:
    data = payload.get("data")
    if not isinstance(data, dict):
        return False
    total = data.get("human_readable_total_including_other_language")
    return isinstance(total, str) and bool(total.strip())


def is_stale_stats(status_code: int, payload: dict) -> bool:
    if status_code == 202 or not _has_total(payload):
        return True
    data = payload.get("data")
    if not isinstance(data, dict):
        return True
    if data.get("is_up_to_date") is False:
        return True
    if data.get("status") == "pending_update":
        return True
    return False


def fetch_wakatime_all_time(
    api_key: str | None,
    *,
    retries: int = 12,
    retry_delay: float = 10.0,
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
                    data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
                    cached_at = payload.get("cached_at") or data.get("modified_at")
                    print(
                        f"[wakatime] attempt {attempt + 1}/{retries}: "
                        f"http={response.status} "
                        f"status={data.get('status')!r} "
                        f"is_up_to_date={data.get('is_up_to_date')!r} "
                        f"percent_calculated={data.get('percent_calculated')!r} "
                        f"cached_at={cached_at!r} "
                        f"total={data.get('human_readable_total_including_other_language')!r}",
                        flush=True,
                    )

                    if not is_stale_stats(response.status, payload):
                        return payload

                    if attempt + 1 < retries:
                        time.sleep(retry_delay)
                        break

                    if _has_total(payload):
                        print(
                            f"[wakatime] warning: stats still stale after {retries} "
                            "attempts; using latest returned value",
                            flush=True,
                        )
                        return payload

                    raise RuntimeError("WakaTime stats remained pending after retries")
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
        print(f"[wakatime] updated {readme_path} -> {total_time}", flush=True)
    else:
        print(f"[wakatime] {readme_path} unchanged ({total_time})", flush=True)


if __name__ == "__main__":
    main()
