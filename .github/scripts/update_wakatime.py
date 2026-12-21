from __future__ import annotations

import base64
import html
import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path


WAKATIME_ALL_TIME_URL = "https://wakatime.com/api/v1/users/current/stats/all_time"
BADGE_LABEL = "Coding"
DEFAULT_DARK_BADGE_PATH = "assets/badges/coding-dark.svg"
DEFAULT_LIGHT_BADGE_PATH = "assets/badges/coding-light.svg"
USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)

THEMES = {
    "dark": {
        "bg": "#1B1B1D",
        "border": "#ffffff2e",
        "icon": "#ffffff",
        "label": "#ffffff",
        "pill": "#F29A94",
        "pill_text": "#333333",
    },
    "light": {
        "bg": "#ffffff",
        "border": "#d4d4d8",
        "icon": "#52525b",
        "label": "#333333",
        "pill": "#CE514F",
        "pill_text": "#ffffff",
    },
}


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


def _estimate_text_width(text: str) -> float:
    width = 0.0
    for ch in text:
        if ch.isdigit():
            width += 7.1
        elif ch in " ,.:;ilIj1":
            width += 3.6
        elif ch in "mwMW":
            width += 9.5
        elif ch.isupper():
            width += 7.8
        else:
            width += 6.4
    return width


def render_coding_svg(total_time: str, *, theme: str = "dark") -> str:
    if theme not in THEMES:
        raise ValueError(f"Unsupported theme: {theme}")

    palette = THEMES[theme]
    pill_x = 75
    pill_w = max(40, round(_estimate_text_width(total_time) + 18))
    total_w = pill_x + pill_w + 5
    pill_cx = pill_x + pill_w / 2
    escaped_time = html.escape(total_time)
    aria_label = html.escape(f"{BADGE_LABEL}: {total_time}")

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{total_w}" height="32" '
        f'viewBox="0 0 {total_w} 32" role="img" aria-label="{aria_label}">\n'
        f"  <title>{aria_label}</title>\n"
        f'  <rect x=".5" y=".5" width="{total_w - 1}" height="31" rx="8" '
        f'fill="{palette["bg"]}" stroke="{palette["border"]}" />\n'
        f'  <rect x="{pill_x}" y="5" width="{pill_w}" height="22" rx="5" '
        f'fill="{palette["pill"]}" stroke="#ffffff24" />\n'
        f'  <g fill="none" stroke="{palette["icon"]}" stroke-width="1.4" '
        f'stroke-linecap="round" stroke-linejoin="round" opacity=".8">\n'
        f'    <circle cx="14.5" cy="16" r="5.25" />\n'
        f'    <path d="M14.5 13v3.25l2.2 1.3" />\n'
        f"  </g>\n"
        f'  <g font-family="ui-sans-serif,system-ui,-apple-system,BlinkMacSystemFont,\'Segoe UI\',sans-serif" '
        f'font-size="12" font-weight="500">\n'
        f'    <text x="27" y="20.25" fill="{palette["label"]}">{BADGE_LABEL}</text>\n'
        f'    <text x="{pill_cx:g}" y="20.25" fill="{palette["pill_text"]}" text-anchor="middle">{escaped_time}</text>\n'
        f"  </g>\n"
        f"</svg>\n"
    )


def write_coding_badges(
    total_time: str,
    *,
    dark_path: str | Path = DEFAULT_DARK_BADGE_PATH,
    light_path: str | Path = DEFAULT_LIGHT_BADGE_PATH,
) -> bool:
    changed = False
    for theme, target in (("dark", Path(dark_path)), ("light", Path(light_path))):
        svg = render_coding_svg(total_time, theme=theme)
        target.parent.mkdir(parents=True, exist_ok=True)
        existing = target.read_text(encoding="utf-8") if target.exists() else None
        if existing != svg:
            target.write_text(svg, encoding="utf-8")
            changed = True
    return changed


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
                    data = (
                        payload.get("data")
                        if isinstance(payload.get("data"), dict)
                        else {}
                    )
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
    dark_path = os.environ.get("CODING_BADGE_DARK", DEFAULT_DARK_BADGE_PATH)
    light_path = os.environ.get("CODING_BADGE_LIGHT", DEFAULT_LIGHT_BADGE_PATH)
    stats = fetch_wakatime_all_time(os.environ.get("WAKATIME_API_KEY"))
    total_time = extract_total_time(stats)
    changed = write_coding_badges(
        total_time,
        dark_path=dark_path,
        light_path=light_path,
    )

    if changed:
        print(
            f"[wakatime] updated {dark_path}, {light_path} -> {total_time}",
            flush=True,
        )
    else:
        print(f"[wakatime] coding badges unchanged ({total_time})", flush=True)


if __name__ == "__main__":
    main()
