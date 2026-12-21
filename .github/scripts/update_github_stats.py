from __future__ import annotations

import html
import json
import math
import os
import urllib.request
from dataclasses import dataclass
from pathlib import Path


GITHUB_GRAPHQL_URL = "https://api.github.com/graphql"
DEFAULT_USERNAME = "27Aaron"
DEFAULT_OUTPUT_DIR = "assets/cards"
USER_AGENT = "27Aaron-profile-stats"

CARD_THEMES = {
    "dark": {
        "bg": "#1B1B1D",
        "border": "#2C2C30",
        "title": "#EE827C",
        "title_peak": "#FFD8D2",
        "eyebrow": "#949499",
        "label": "#A1A1AA",
        "value": "#F2F2F4",
        "badge_fg": "#E4E4E7",
        "muted": "#71717A",
        "icon": "#F2B582",
        "ring": "#EE827C",
        "ring_track": "#2C2C30",
        "divider": "#27272B",
        "rule": "#323236",
        "other": "#52525B",
    },
    "light": {
        "bg": "#F7F2EE",
        "border": "#E4DCD4",
        "title": "#CE514F",
        "title_peak": "#EE827C",
        "eyebrow": "#7C746E",
        "label": "#6E686A",
        "value": "#222022",
        "badge_fg": "#2B2A2C",
        "muted": "#8C837C",
        "icon": "#D9625D",
        "ring": "#EE827C",
        "ring_track": "#E6DDD5",
        "divider": "#E8E0D8",
        "rule": "#DDD3C9",
        "other": "#A8A098",
    },
}

LANGUAGE_PALETTE: dict[str, tuple[str, str]] = {
    "Rust": ("#EE9A74", "#BF5E3E"),
    "TypeScript": ("#7FB8DF", "#3D7AA3"),
    "JavaScript": ("#F2C478", "#B8781C"),
    "Kotlin": ("#C2A2E8", "#7D5EA0"),
    "Python": ("#F2C478", "#B8781C"),
    "Go": ("#84CCCA", "#2E8088"),
    "HTML": ("#EE827C", "#CE514F"),
    "CSS": ("#B69CE0", "#765A9E"),
    "Nix": ("#9FA8E8", "#5C67A8"),
    "Shell": ("#8BC799", "#3D8051"),
    "C": ("#9CB4D4", "#4F6D94"),
    "C++": ("#E392B4", "#B34B78"),
    "Swift": ("#F29979", "#C85A34"),
    "Vue": ("#82CFA5", "#2F855A"),
    "Svelte": ("#EE9374", "#C95533"),
    "Java": ("#E5A77B", "#B36835"),
    "SCSS": ("#E09AC2", "#A84E82"),
    "Dockerfile": ("#7FB8DF", "#3D7AA3"),
    "Lua": ("#8FA6E6", "#4B64AD"),
    "Ruby": ("#E5888A", "#B84044"),
    "PHP": ("#A5A4DE", "#5E5CA6"),
}

FALLBACK_PALETTE: list[tuple[str, str]] = [
    ("#EE9A74", "#BF5E3E"),
    ("#7FB8DF", "#3D7AA3"),
    ("#F2C478", "#B8781C"),
    ("#C2A2E8", "#7D5EA0"),
    ("#EE827C", "#CE514F"),
    ("#84CCCA", "#2E8088"),
    ("#8BC799", "#3D8051"),
]

STACK_OS_BADGES = (
    {
        "label": "NixOS",
        "width": 70,
        "icon_size": 13.0,
        "icon_x": 8.5,
        "text_x": 27.0,
        "dark_icon": "#C2A2E8",
        "light_icon": "#7D5EA0",
        "path": "M7.352 1.592l-1.364.002L5.32 2.75l1.557 2.713-3.137-.008-1.32 2.34H14.11l-1.353-2.332-3.192-.006-2.214-3.865zm6.175 0l-2.687.025 5.846 10.127 1.341-2.34-1.59-2.765 2.24-3.85-.683-1.182h-1.336l-1.57 2.705-1.56-2.72zm6.887 4.195l-5.846 10.125 2.696-.008 1.601-2.76 4.453.016.682-1.183-.666-1.157-3.13-.008L21.778 8.1l-1.365-2.313zM9.432 8.086l-2.696.008-1.601 2.76-4.453-.016L0 12.02l.666 1.157 3.13.008-1.575 2.71 1.365 2.315L9.432 8.086zM7.33 12.25l-.006.01-.002-.004-1.342 2.34 1.59 2.765-2.24 3.85.684 1.182H7.35l.004-.006h.001l1.567-2.698 1.558 2.72 2.688-.026-.004-.006h.01L7.33 12.25zm2.55 3.93l1.354 2.332 3.192.006 2.215 3.865 1.363-.002.668-1.156-1.557-2.713 3.137.008 1.32-2.34H9.881Z",
    },
    {
        "label": "macOS",
        "width": 74,
        "icon_size": 12.5,
        "icon_x": 8.5,
        "text_x": 26.5,
        "dark_icon": "#EE827C",
        "light_icon": "#CE514F",
        "path": "M12.152 6.896c-.948 0-2.415-1.078-3.96-1.04-2.04.027-3.91 1.183-4.961 3.014-2.117 3.675-.546 9.103 1.519 12.09 1.013 1.454 2.208 3.09 3.792 3.039 1.52-.065 2.09-.987 3.935-.987 1.831 0 2.35.987 3.96.948 1.637-.026 2.676-1.48 3.676-2.948 1.156-1.688 1.636-3.325 1.662-3.415-.039-.013-3.182-1.221-3.22-4.857-.026-3.04 2.48-4.494 2.597-4.559-1.429-2.09-3.623-2.324-4.39-2.376-2-.156-3.675 1.09-4.61 1.09zM15.53 3.83c.843-1.012 1.4-2.427 1.245-3.83-1.207.052-2.662.805-3.532 1.818-.78.896-1.454 2.338-1.273 3.714 1.338.104 2.715-.688 3.559-1.701",
    },
)

STACK_LANG_BADGES = (
    {
        "label": "Rust",
        "width": 62,
        "icon_size": 14.0,
        "icon_x": 8.0,
        "text_x": 27.5,
        "dark_icon": "#EE9A74",
        "light_icon": "#BF5E3E",
        "path": "M23.8346 11.7033l-1.0073-.6236a13.7268 13.7268 0 00-.0283-.2936l.8656-.8069a.3483.3483 0 00-.1154-.578l-1.1066-.414a8.4958 8.4958 0 00-.087-.2856l.6904-.9587a.3462.3462 0 00-.2257-.5446l-1.1663-.1894a9.3574 9.3574 0 00-.1407-.2622l.49-1.0761a.3437.3437 0 00-.0274-.3361.3486.3486 0 00-.3006-.154l-1.1845.0416a6.7444 6.7444 0 00-.1873-.2268l.2723-1.153a.3472.3472 0 00-.417-.4172l-1.1532.2724a14.0183 14.0183 0 00-.2278-.1873l.0415-1.1845a.3442.3442 0 00-.49-.328l-1.076.491c-.0872-.0476-.1742-.0952-.2623-.1407l-.1903-1.1673A.3483.3483 0 0016.256.955l-.9597.6905a8.4867 8.4867 0 00-.2855-.086l-.414-1.1066a.3483.3483 0 00-.5781-.1154l-.8069.8666a9.2936 9.2936 0 00-.2936-.0284L12.2946.1683a.3462.3462 0 00-.5892 0l-.6236 1.0073a13.7383 13.7383 0 00-.2936.0284L9.9803.3374a.3462.3462 0 00-.578.1154l-.4141 1.1065c-.0962.0274-.1903.0567-.2855.086L7.744.955a.3483.3483 0 00-.5447.2258L7.009 2.348a9.3574 9.3574 0 00-.2622.1407l-1.0762-.491a.3462.3462 0 00-.49.328l.0416 1.1845a7.9826 7.9826 0 00-.2278.1873L3.8413 3.425a.3472.3472 0 00-.4171.4171l.2713 1.1531c-.0628.075-.1255.1509-.1863.2268l-1.1845-.0415a.3462.3462 0 00-.328.49l.491 1.0761a9.167 9.167 0 00-.1407.2622l-1.1662.1894a.3483.3483 0 00-.2258.5446l.6904.9587a13.303 13.303 0 00-.087.2855l-1.1065.414a.3483.3483 0 00-.1155.5781l.8656.807a9.2936 9.2936 0 00-.0283.2935l-1.0073.6236a.3442.3442 0 000 .5892l1.0073.6236c.008.0982.0182.1964.0283.2936l-.8656.8079a.3462.3462 0 00.1155.578l1.1065.4141c.0273.0962.0567.1914.087.2855l-.6904.9587a.3452.3452 0 00.2268.5447l1.1662.1893c.0456.088.0922.1751.1408.2622l-.491 1.0762a.3462.3462 0 00.328.49l1.1834-.0415c.0618.0769.1235.1528.1873.2277l-.2713 1.1541a.3462.3462 0 00.4171.4161l1.153-.2713c.075.0638.151.1255.2279.1863l-.0415 1.1845a.3442.3442 0 00.49.327l1.0761-.49c.087.0486.1741.0951.2622.1407l.1903 1.1662a.3483.3483 0 00.5447.2268l.9587-.6904a9.299 9.299 0 00.2855.087l.414 1.1066a.3452.3452 0 00.5781.1154l.8079-.8656c.0972.0111.1954.0203.2936.0294l.6236 1.0073a.3472.3472 0 00.5892 0l.6236-1.0073c.0982-.0091.1964-.0183.2936-.0294l.8069.8656a.3483.3483 0 00.578-.1154l.4141-1.1066a8.4626 8.4626 0 00.2855-.087l.9587.6904a.3452.3452 0 00.5447-.2268l.1903-1.1662c.088-.0456.1751-.0931.2622-.1407l1.0762.49a.3472.3472 0 00.49-.327l-.0415-1.1845a6.7267 6.7267 0 00.2267-.1863l1.1531.2713a.3472.3472 0 00.4171-.416l-.2713-1.1542c.0628-.0749.1255-.1508.1863-.2278l1.1845.0415a.3442.3442 0 00.328-.49l-.49-1.076c.0475-.0872.0951-.1742.1407-.2623l1.1662-.1893a.3483.3483 0 00.2258-.5447l-.6904-.9587.087-.2855 1.1066-.414a.3462.3462 0 00.1154-.5781l-.8656-.8079c.0101-.0972.0202-.1954.0283-.2936l1.0073-.6236a.3442.3442 0 000-.5892zm-6.7413 8.3551a.7138.7138 0 01.2986-1.396.714.714 0 11-.2997 1.396zm-.3422-2.3142a.649.649 0 00-.7715.5l-.3573 1.6685c-1.1035.501-2.3285.7795-3.6193.7795a8.7368 8.7368 0 01-3.6951-.814l-.3574-1.6684a.648.648 0 00-.7714-.499l-1.473.3158a8.7216 8.7216 0 01-.7613-.898h7.1676c.081 0 .1356-.0141.1356-.088v-2.536c0-.074-.0536-.0881-.1356-.0881h-2.0966v-1.6077h2.2677c.2065 0 1.1065.0587 1.394 1.2088.0901.3533.2875 1.5044.4232 1.8729.1346.413.6833 1.2381 1.2685 1.2381h3.5716a.7492.7492 0 00.1296-.0131 8.7874 8.7874 0 01-.8119.9526zM6.8369 20.024a.714.714 0 11-.2997-1.396.714.714 0 01.2997 1.396zM4.1177 8.9972a.7137.7137 0 11-1.304.5791.7137.7137 0 011.304-.579zm-.8352 1.9813l1.5347-.6824a.65.65 0 00.33-.8585l-.3158-.7147h1.2432v5.6025H3.5669a8.7753 8.7753 0 01-.2834-3.348zm6.7343-.5437V8.7836h2.9601c.153 0 1.0792.1772 1.0792.8697 0 .575-.7107.7815-1.2948.7815zm10.7574 1.4862c0 .2187-.008.4363-.0243.651h-.9c-.09 0-.1265.0586-.1265.1477v.413c0 .973-.5487 1.1846-1.0296 1.2382-.4576.0517-.9648-.1913-1.0275-.4717-.2704-1.5186-.7198-1.8436-1.4305-2.4034.8817-.5599 1.799-1.386 1.799-2.4915 0-1.1936-.819-1.9458-1.3769-2.3153-.7825-.5163-1.6491-.6195-1.883-.6195H5.4682a8.7651 8.7651 0 014.907-2.7699l1.0974 1.151a.648.648 0 00.9182.0213l1.227-1.1743a8.7753 8.7753 0 016.0044 4.2762l-.8403 1.8982a.652.652 0 00.33.8585l1.6178.7188c.0283.2875.0425.577.0425.8717zm-9.3006-9.5993a.7128.7128 0 11.984 1.0316.7137.7137 0 01-.984-1.0316zm8.3389 6.71a.7107.7107 0 01.9395-.3625.7137.7137 0 11-.9405.3635z",
    },
    {
        "label": "Python",
        "width": 74,
        "icon_size": 12.5,
        "icon_x": 8.5,
        "text_x": 26.5,
        "dark_icon": "#F2C478",
        "light_icon": "#B8781C",
        "path": "M11.858 0c-.978.005-1.913.088-2.736.234C6.7.662 6.26 1.558 6.26 3.21v2.182h5.725v.727H4.111c-1.664 0-3.121 1-3.577 2.903-.526 2.181-.549 3.542 0 5.82.407 1.694 1.379 2.902 3.043 2.902h1.969v-2.616c0-1.89 1.635-3.557 3.576-3.557h5.72c1.591 0 2.862-1.31 2.862-2.91v-5.45c0-1.553-1.309-2.718-2.863-2.977A18 18 0 0 0 11.858 0M8.762 1.755c.591 0 1.074.491 1.074 1.095 0 .601-.483 1.087-1.074 1.087A1.08 1.08 0 0 1 7.688 2.85c0-.604.48-1.095 1.074-1.095m9.656 4.364v2.543c0 1.971-1.671 3.63-3.577 3.63H9.122c-1.566 0-2.862 1.34-2.862 2.91v5.452c0 1.551 1.349 2.464 2.862 2.91 1.813.532 3.55.628 5.72 0 1.44-.418 2.862-1.258 2.862-2.91V18.47h-5.719v-.727h8.582c1.664 0 2.284-1.16 2.862-2.903.598-1.793.573-3.518 0-5.819-.41-1.656-1.196-2.903-2.862-2.903zm-3.216 13.807a1.08 1.08 0 0 1 1.074 1.088c0 .604-.48 1.094-1.074 1.094-.592 0-1.075-.49-1.075-1.094 0-.601.483-1.088 1.075-1.088",
    },
    {
        "label": "TypeScript",
        "width": 92,
        "icon_size": 12.0,
        "icon_x": 8.5,
        "text_x": 26.0,
        "dark_icon": "#7FB8DF",
        "light_icon": "#3D7AA3",
        "path": "M1.125 0C.502 0 0 .502 0 1.125v21.75C0 23.498.502 24 1.125 24h21.75c.623 0 1.125-.502 1.125-1.125V1.125C24 .502 23.498 0 22.875 0zm17.363 9.75c.612 0 1.154.037 1.627.111a6.38 6.38 0 0 1 1.306.34v2.458a3.95 3.95 0 0 0-.643-.361 5.093 5.093 0 0 0-.717-.26 5.453 5.453 0 0 0-1.426-.2c-.3 0-.573.028-.819.086a2.1 2.1 0 0 0-.623.242c-.17.104-.3.229-.393.374a.888.888 0 0 0-.14.49c0 .196.053.373.156.529.104.156.252.304.443.444s.423.276.696.41c.273.135.582.274.926.416.47.197.892.407 1.266.628.374.222.695.473.963.753.268.279.472.598.614.957.142.359.214.776.214 1.253 0 .657-.125 1.21-.373 1.656a3.033 3.033 0 0 1-1.012 1.085 4.38 4.38 0 0 1-1.487.596c-.566.12-1.163.18-1.79.18a9.916 9.916 0 0 1-1.84-.164 5.544 5.544 0 0 1-1.512-.493v-2.63a5.033 5.033 0 0 0 3.237 1.2c.333 0 .624-.03.872-.09.249-.06.456-.144.623-.25.166-.108.29-.234.373-.38a1.023 1.023 0 0 0-.074-1.089 2.12 2.12 0 0 0-.537-.5 5.597 5.597 0 0 0-.807-.444 27.72 27.72 0 0 0-1.007-.436c-.918-.383-1.602-.852-2.053-1.405-.45-.553-.676-1.222-.676-2.005 0-.614.123-1.141.369-1.582.246-.441.58-.804 1.004-1.089a4.494 4.494 0 0 1 1.47-.629 7.536 7.536 0 0 1 1.77-.201zm-15.113.188h9.563v2.166H9.506v9.646H6.789v-9.646H3.375z",
    },
    {
        "label": "Go",
        "width": 52,
        "icon_size": 15.5,
        "icon_x": 7.5,
        "text_x": 28.0,
        "dark_icon": "#84CCCA",
        "light_icon": "#2E8088",
        "path": "M1.811 10.231c-.047 0-.058-.023-.035-.059l.246-.315c.023-.035.081-.058.128-.058h4.172c.046 0 .058.035.035.07l-.199.303c-.023.036-.082.07-.117.07zM.047 11.306c-.047 0-.059-.023-.035-.058l.245-.316c.023-.035.082-.058.129-.058h5.328c.047 0 .07.035.058.07l-.093.28c-.012.047-.058.07-.105.07zm2.828 1.075c-.047 0-.059-.035-.035-.07l.163-.292c.023-.035.07-.07.117-.07h2.337c.047 0 .07.035.07.082l-.023.28c0 .047-.047.082-.082.082zm12.129-2.36c-.736.187-1.239.327-1.963.514-.176.046-.187.058-.34-.117-.174-.199-.303-.327-.548-.444-.737-.362-1.45-.257-2.115.175-.795.514-1.204 1.274-1.192 2.22.011.935.654 1.706 1.577 1.835.795.105 1.46-.175 1.987-.77.105-.13.198-.27.315-.434H10.47c-.245 0-.304-.152-.222-.35.152-.362.432-.97.596-1.274a.315.315 0 01.292-.187h4.253c-.023.316-.023.631-.07.947a4.983 4.983 0 01-.958 2.29c-.841 1.11-1.94 1.8-3.33 1.986-1.145.152-2.209-.07-3.143-.77-.865-.655-1.356-1.52-1.484-2.595-.152-1.274.222-2.419.993-3.424.83-1.086 1.928-1.776 3.272-2.02 1.098-.2 2.15-.07 3.096.571.62.41 1.063.97 1.356 1.648.07.105.023.164-.117.2m3.868 6.461c-1.064-.024-2.034-.328-2.852-1.029a3.665 3.665 0 01-1.262-2.255c-.21-1.32.152-2.489.947-3.529.853-1.122 1.881-1.706 3.272-1.95 1.192-.21 2.314-.095 3.33.595.923.63 1.496 1.484 1.648 2.605.198 1.578-.257 2.863-1.344 3.962-.771.783-1.718 1.273-2.805 1.495-.315.06-.63.07-.934.106zm2.78-4.72c-.011-.153-.011-.27-.034-.387-.21-1.157-1.274-1.81-2.384-1.554-1.087.245-1.788.935-2.045 2.033-.21.912.234 1.835 1.075 2.21.643.28 1.285.244 1.905-.07.923-.48 1.425-1.228 1.484-2.233z",
    },
)


@dataclass(frozen=True)
class LanguageShare:
    name: str
    bytes_count: int
    percent: float
    dark_color: str
    light_color: str


@dataclass(frozen=True)
class ProfileStats:
    username: str
    stars: int
    commits: int
    prs: int
    issues: int
    contributed_to: int
    public_repos: int
    languages: tuple[LanguageShare, ...]


def format_compact(value: int) -> str:
    if value >= 1_000_000:
        formatted = f"{value / 1_000_000:.1f}"
        if formatted.endswith(".0"):
            formatted = formatted[:-2]
        return f"{formatted}M"
    if value >= 10_000:
        return f"{value / 1_000:.1f}k"
    if value >= 1_000:
        formatted = f"{value / 1_000:.1f}"
        if formatted.endswith(".0"):
            formatted = formatted[:-2]
        return f"{formatted}k"
    return str(value)


def _exponential_cdf(x: float) -> float:
    return 1.0 - math.pow(2.0, -x)


def _log_normal_cdf(x: float) -> float:
    return x / (1.0 + x)


def calculate_rank(
    *,
    commits: int,
    prs: int,
    issues: int,
    stars: int,
    contributed_to: int,
) -> tuple[str, float]:
    """Compute rank letter and percentile (0-100, lower is better) following standard stats weighting."""
    commits_weight, commits_median = 2.0, 1000.0
    prs_weight, prs_median = 3.0, 50.0
    issues_weight, issues_median = 1.0, 25.0
    stars_weight, stars_median = 4.0, 50.0
    contrib_weight, contrib_median = 1.5, 10.0

    total_weight = (
        commits_weight + prs_weight + issues_weight + stars_weight + contrib_weight
    )
    score = (
        commits_weight * _exponential_cdf(commits / commits_median)
        + prs_weight * _exponential_cdf(prs / prs_median)
        + issues_weight * _exponential_cdf(issues / issues_median)
        + stars_weight * _log_normal_cdf(stars / stars_median)
        + contrib_weight * _log_normal_cdf(contributed_to / contrib_median)
    ) / total_weight

    percentile = max(0.0, min(100.0, (1.0 - score) * 100.0))
    thresholds = [
        (1.0, "S"),
        (12.5, "A+"),
        (25.0, "A"),
        (37.5, "A-"),
        (50.0, "B+"),
        (62.5, "B"),
        (75.0, "B-"),
        (87.5, "C+"),
        (100.0, "C"),
    ]
    for limit, level in thresholds:
        if percentile <= limit:
            return level, percentile
    return "C", percentile


def aggregate_languages(
    language_bytes: dict[str, int],
    *,
    max_items: int = 7,
) -> tuple[LanguageShare, ...]:
    filtered = [(k, v) for k, v in language_bytes.items() if v > 0]
    if not filtered:
        return ()

    filtered.sort(key=lambda item: (-item[1], item[0].lower()))
    total = sum(v for _, v in filtered)
    if total <= 0:
        return ()

    items: list[LanguageShare] = []
    if len(filtered) > max_items + 1:
        top = filtered[:max_items]
        other_bytes = sum(v for _, v in filtered[max_items:])
    else:
        top = filtered
        other_bytes = 0

    for idx, (name, size) in enumerate(top):
        dark_c, light_c = LANGUAGE_PALETTE.get(
            name, FALLBACK_PALETTE[idx % len(FALLBACK_PALETTE)]
        )
        items.append(
            LanguageShare(
                name=name,
                bytes_count=size,
                percent=(size / total) * 100.0,
                dark_color=dark_c,
                light_color=light_c,
            )
        )

    if other_bytes > 0:
        items.append(
            LanguageShare(
                name="Other",
                bytes_count=other_bytes,
                percent=(other_bytes / total) * 100.0,
                dark_color=CARD_THEMES["dark"]["other"],
                light_color=CARD_THEMES["light"]["other"],
            )
        )

    return tuple(items)


def _graphql_request(token: str, query: str, variables: dict) -> dict:
    payload = json.dumps({"query": query, "variables": variables}).encode("utf-8")
    request = urllib.request.Request(
        GITHUB_GRAPHQL_URL,
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": USER_AGENT,
        },
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        body = json.loads(response.read().decode("utf-8"))
    if body.get("errors"):
        raise RuntimeError(f"GitHub GraphQL error: {body['errors']}")
    return body["data"]


def fetch_github_stats(username: str, token: str | None) -> ProfileStats:
    if not token or not token.strip():
        raise ValueError("GITHUB_TOKEN is required")
    token = token.strip()

    user_query = """
    query($login: String!, $after: String) {
      user(login: $login) {
        repositories(
          first: 100
          after: $after
          ownerAffiliations: OWNER
          isFork: false
          privacy: PUBLIC
          orderBy: {field: UPDATED_AT, direction: DESC}
        ) {
          pageInfo { hasNextPage endCursor }
          nodes {
            stargazerCount
            languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
              edges {
                size
                node { name }
              }
            }
          }
        }
        pullRequests(first: 1) { totalCount }
        issues(first: 1) { totalCount }
        repositoriesContributedTo(
          first: 1
          contributionTypes: [COMMIT, ISSUE, PULL_REQUEST, REPOSITORY]
        ) { totalCount }
        contributionsCollection {
          contributionYears
          totalCommitContributions
          restrictedContributionsCount
        }
      }
    }
    """

    repos: list[dict] = []
    after: str | None = None
    first_user: dict | None = None

    while True:
        data = _graphql_request(
            token, user_query, {"login": username, "after": after}
        )
        user = data.get("user")
        if not isinstance(user, dict):
            raise ValueError(f"GitHub user not found: {username}")
        if first_user is None:
            first_user = user
        repo_conn = user["repositories"]
        repos.extend(repo_conn["nodes"])
        page_info = repo_conn["pageInfo"]
        if not page_info.get("hasNextPage"):
            break
        after = page_info.get("endCursor")

    assert first_user is not None
    years: list[int] = first_user["contributionsCollection"].get(
        "contributionYears", []
    )
    if years:
        year_fields = "\n".join(
            f'y{y}: contributionsCollection(from: "{y}-01-01T00:00:00Z", to: "{y}-12-31T23:59:59Z") '
            "{ totalCommitContributions restrictedContributionsCount }"
            for y in years
        )
        years_query = f"query($login: String!) {{ user(login: $login) {{ {year_fields} }} }}"
        years_data = _graphql_request(token, years_query, {"login": username})["user"]
        commits = sum(
            years_data[f"y{y}"]["totalCommitContributions"]
            + years_data[f"y{y}"]["restrictedContributionsCount"]
            for y in years
        )
    else:
        cc = first_user["contributionsCollection"]
        commits = cc["totalCommitContributions"] + cc["restrictedContributionsCount"]

    stars = sum(repo["stargazerCount"] for repo in repos)
    lang_bytes: dict[str, int] = {}
    for repo in repos:
        for edge in repo["languages"]["edges"]:
            lang_name = edge["node"]["name"]
            lang_bytes[lang_name] = lang_bytes.get(lang_name, 0) + edge["size"]

    return ProfileStats(
        username=username,
        stars=stars,
        commits=commits,
        prs=first_user["pullRequests"]["totalCount"],
        issues=first_user["issues"]["totalCount"],
        contributed_to=first_user["repositoriesContributedTo"]["totalCount"],
        public_repos=len(repos),
        languages=aggregate_languages(lang_bytes),
    )


def _render_stack_pills(badges: tuple[dict, ...], y_top: int, theme: str) -> str:
    c = CARD_THEMES[theme]
    parts: list[str] = []
    cx = 0
    gap = 6
    h = 24
    for b in badges:
        w = b["width"]
        s = b["icon_size"]
        scale = s / 24.0
        ix = b["icon_x"]
        iy = (h - s) / 2.0
        ic = b["dark_icon"] if theme == "dark" else b["light_icon"]
        parts.append(
            f'  <g transform="translate({cx}, {y_top})">\n'
            f'    <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="6" fill="{c["bg"]}" stroke="{c["border"]}" stroke-width="1" />\n'
            f'    <g transform="translate({ix:.2f}, {iy:.2f}) scale({scale:.5f})">\n'
            f'      <path d="{b["path"]}" fill="{ic}" />\n'
            f"    </g>\n"
            f'    <text x="{b["text_x"]:g}" y="15.75" fill="{c["badge_fg"]}" font-family="-apple-system, BlinkMacSystemFont, \'Segoe UI\', Helvetica, Arial, sans-serif" font-size="11.5" font-weight="500">{html.escape(b["label"])}</text>\n'
            f"  </g>"
        )
        cx += w + gap
    return "\n".join(parts)


def render_overview_svg(stats: ProfileStats, *, theme: str = "dark") -> str:
    if theme not in CARD_THEMES:
        raise ValueError(f"Unsupported theme: {theme}")

    c = CARD_THEMES[theme]
    total_w, h = 832, 148
    stack_w = 298
    card_x = 316
    card_w = total_w - card_x  # 516
    divider_x = card_w // 2  # 258 (50:50 balanced split)
    pad_x = 18
    left_end = divider_x - pad_x  # 240

    # Left section (x=0..298): frameless Operating Systems & Programming Languages
    if theme == "dark":
        sheen_stops = [
            ("0%", "#949499"),
            ("28%", "#EE827C"),
            ("54%", "#F8F8F8"),
            ("76%", "#F5BEB6"),
            ("100%", "#949499"),
        ]
        pulse_stops = [
            ("0%", "#EE827C", "0"),
            ("45%", "#EE827C", "0.9"),
            ("72%", "#FFD8D2", "0.95"),
            ("100%", "#EE827C", "0"),
        ]
        icon_fill_op = "0.12"
        halo_os = f'\n  <line class="fx-motion" x1="178" y1="22" x2="{stack_w}" y2="22" stroke="url(#os-rule-pulse)" stroke-width="2.5" stroke-opacity="0.22" mask="url(#os-mask)" />'
        halo_lang = f'\n  <line class="fx-motion" x1="212" y1="94" x2="{stack_w}" y2="94" stroke="url(#lang-rule-pulse)" stroke-width="2.5" stroke-opacity="0.22" mask="url(#lang-mask)" />'
    else:
        sheen_stops = [
            ("0%", "#7C746E"),
            ("28%", "#B84342"),
            ("52%", "#EE827C"),
            ("74%", "#CE514F"),
            ("100%", "#7C746E"),
        ]
        pulse_stops = [
            ("0%", "#CE514F", "0"),
            ("48%", "#CE514F", "0.85"),
            ("72%", "#EE827C", "0.9"),
            ("100%", "#CE514F", "0"),
        ]
        icon_fill_op = "0.14"
        halo_os = ""
        halo_lang = ""

    s_stops = "\n      ".join(f'<stop offset="{o}" stop-color="{col}" />' for o, col in sheen_stops)
    p_stops = "\n      ".join(f'<stop offset="{o}" stop-color="{col}" stop-opacity="{op}" />' for o, col, op in pulse_stops)
    os_pills = _render_stack_pills(STACK_OS_BADGES, 40, theme)
    lang_pills = _render_stack_pills(STACK_LANG_BADGES, 112, theme)

    # Right card (x=316..832, width=516): 50:50 GitHub Stats + rank ring | Top Languages
    level, percentile = calculate_rank(
        commits=stats.commits,
        prs=stats.prs,
        issues=stats.issues,
        stars=stats.stars,
        contributed_to=stats.contributed_to,
    )
    ring_r = 9.5
    circumference = 2.0 * math.pi * ring_r
    progress = max(0.12, min(0.96, (100.0 - percentile) / 100.0))
    dash_offset = circumference * (1.0 - progress)
    ring_cx, ring_cy = left_end - ring_r - 1.1, 22.5
    ring_font_size = "9.5" if len(level) == 1 else "8"
    ring_text_y = "3.3" if len(level) == 1 else "2.8"
    ring_glow_op = "0.14" if theme == "dark" else "0.12"

    rows = [
        (
            "Total Stars",
            format_compact(stats.stars),
            '<path d="M5.5 1.3l1.3 2.64 2.91.42-2.1 2.05.5 2.9L5.5 7.93 2.89 9.31l.5-2.9-2.1-2.05 2.91-.42z" />',
        ),
        (
            "Total Commits",
            format_compact(stats.commits),
            '<circle cx="5.5" cy="5.5" r="1.9" /><path d="M1 5.5h2.6M7.4 5.5H10" />',
        ),
        (
            "Total PRs",
            format_compact(stats.prs),
            '<circle cx="2.8" cy="2.4" r="1.3" /><circle cx="2.8" cy="8.6" r="1.3" /><circle cx="8.2" cy="8.6" r="1.3" /><path d="M2.8 3.7v3.6M8.2 7.3V4.4A1.8 1.8 0 0 0 6.4 2.6H5.1" />',
        ),
        (
            "Total Issues",
            format_compact(stats.issues),
            '<circle cx="5.5" cy="5.5" r="4.2" /><path d="M5.5 3.4v2.4" /><circle cx="5.5" cy="7.7" r="0.45" fill="currentColor" stroke="none" />',
        ),
        (
            "Contributed to",
            format_compact(stats.contributed_to),
            '<rect x="1.8" y="1.5" width="7.4" height="8" rx="1.3" /><path d="M4.1 1.5v8M6.4 4h1.3" />',
        ),
    ]

    row_parts: list[str] = []
    start_y = 51
    row_gap = 20
    for idx, (label, value, icon_svg) in enumerate(rows):
        y = start_y + idx * row_gap
        row_parts.append(
            f'    <g transform="translate({pad_x}, {y - 8.7:.1f})" fill="none" stroke="{c["icon"]}" '
            f'color="{c["icon"]}" stroke-width="1.2" stroke-linecap="round" stroke-linejoin="round">\n'
            f"      {icon_svg}\n"
            f"    </g>\n"
            f'    <text x="{pad_x + 17}" y="{y}" fill="{c["label"]}" font-family="-apple-system, BlinkMacSystemFont, \'Segoe UI\', Helvetica, Arial, sans-serif" '
            f'font-size="11" font-weight="500">{html.escape(label)}</text>\n'
            f'    <text x="{left_end}" y="{y}" fill="{c["value"]}" text-anchor="end" '
            f'font-family="ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, \'Liberation Mono\', monospace" '
            f'font-size="11" font-weight="600">{html.escape(value)}</text>'
        )

    right_x = divider_x + pad_x  # 276
    right_end = card_w - pad_x  # 498
    bar_w = right_end - right_x  # 222
    bar_y = 43
    bar_h = 7
    gap = 1.8
    langs = stats.languages

    bar_segments: list[str] = []
    if langs:
        total_gap = gap * (len(langs) - 1)
        usable_w = max(1.0, bar_w - total_gap)
        raw_widths = [max(3.0, usable_w * (item.percent / 100.0)) for item in langs]
        scale = usable_w / sum(raw_widths)
        widths = [rw * scale for rw in raw_widths]

        cursor_x = float(right_x)
        for idx, (item, seg_w) in enumerate(zip(langs, widths)):
            fill = item.dark_color if theme == "dark" else item.light_color
            if idx == len(langs) - 1:
                seg_w = max(2.0, right_end - cursor_x)
            bar_segments.append(
                f'      <rect x="{cursor_x:.2f}" y="{bar_y}" width="{seg_w:.2f}" '
                f'height="{bar_h}" rx="1.2" fill="{fill}" />'
            )
            cursor_x += seg_w + gap
    else:
        bar_segments.append(
            f'      <rect x="{right_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" '
            f'rx="3.5" fill="{c["ring_track"]}" />'
        )

    legend_parts: list[str] = []
    cols = 2
    rows_per_col = 4
    col_gutter = 16.0
    col_widths = (112.0, bar_w - 112.0 - col_gutter)
    legend_start_y = 71
    for idx, item in enumerate(langs[: cols * rows_per_col]):
        col = idx // rows_per_col
        row = idx % rows_per_col
        x = right_x if col == 0 else right_x + col_widths[0] + col_gutter
        y = legend_start_y + row * row_gap
        fill = item.dark_color if theme == "dark" else item.light_color
        pct_text = f"{item.percent:.1f}%"
        val_x = x + col_widths[col]
        legend_parts.append(
            f'    <circle cx="{x + 3:.1f}" cy="{y - 3.6:.1f}" r="3" fill="{fill}" />\n'
            f'    <text x="{x + 11:.1f}" y="{y}" fill="{c["value"]}" '
            f'font-family="-apple-system, BlinkMacSystemFont, \'Segoe UI\', Helvetica, Arial, sans-serif" '
            f'font-size="10.5" font-weight="500">{html.escape(item.name)}</text>\n'
            f'    <text x="{val_x:.1f}" y="{y}" fill="{c["eyebrow"]}" text-anchor="end" '
            f'font-family="ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, \'Liberation Mono\', monospace" '
            f'font-size="10" font-weight="500">{pct_text}</text>'
        )

    rows_block = "\n".join(row_parts)
    bars_block = "\n".join(bar_segments)
    legend_block = "\n".join(legend_parts)
    meta_text = f"{stats.public_repos} REPOS"
    top_hilite_op = "0.05" if theme == "dark" else "0.65"

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{total_w}" height="{h}" '
        f'viewBox="0 0 {total_w} {h}" fill="none" role="img" aria-label="Tech Stack, GitHub Stats, and Top Languages">\n'
        f"  <title>Tech Stack, GitHub Stats, and Top Languages</title>\n"
        f"  <defs>\n"
        f'    <linearGradient id="os-rule-base" x1="178" y1="0" x2="{stack_w}" y2="0" gradientUnits="userSpaceOnUse">\n'
        f'      <stop offset="0%" stop-color="{c["rule"]}" stop-opacity="0.95" />\n'
        f'      <stop offset="100%" stop-color="{c["rule"]}" stop-opacity="0" />\n'
        f"    </linearGradient>\n"
        f'    <linearGradient id="os-mask-grad" x1="178" y1="0" x2="{stack_w}" y2="0" gradientUnits="userSpaceOnUse">\n'
        f'      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="1" />\n'
        f'      <stop offset="85%" stop-color="#FFFFFF" stop-opacity="0.5" />\n'
        f'      <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0" />\n'
        f"    </linearGradient>\n"
        f'    <mask id="os-mask">\n'
        f'      <rect x="178" y="18" width="{stack_w - 178}" height="8" fill="url(#os-mask-grad)" />\n'
        f"    </mask>\n"
        f'    <linearGradient id="os-sheen" x1="-100" y1="0" x2="-10" y2="0" gradientUnits="userSpaceOnUse">\n'
        f"      {s_stops}\n"
        f'      <animate attributeName="x1" values="-100;220;220" keyTimes="0;0.24;1" calcMode="spline" keySplines="0.42 0 0.2 1;0 0 1 1" dur="6.4s" begin="0.4s" repeatCount="indefinite" />\n'
        f'      <animate attributeName="x2" values="-10;310;310" keyTimes="0;0.24;1" calcMode="spline" keySplines="0.42 0 0.2 1;0 0 1 1" dur="6.4s" begin="0.4s" repeatCount="indefinite" />\n'
        f"    </linearGradient>\n"
        f'    <linearGradient id="os-rule-pulse" x1="124" y1="0" x2="178" y2="0" gradientUnits="userSpaceOnUse">\n'
        f"      {p_stops}\n"
        f'      <animate attributeName="x1" values="124;124;{stack_w};{stack_w}" keyTimes="0;0.17;0.37;1" calcMode="spline" keySplines="0 0 1 1;0.25 0.1 0.25 1;0 0 1 1" dur="6.4s" begin="0.4s" repeatCount="indefinite" />\n'
        f'      <animate attributeName="x2" values="178;178;{stack_w + 54};{stack_w + 54}" keyTimes="0;0.17;0.37;1" calcMode="spline" keySplines="0 0 1 1;0.25 0.1 0.25 1;0 0 1 1" dur="6.4s" begin="0.4s" repeatCount="indefinite" />\n'
        f"    </linearGradient>\n"
        f'    <linearGradient id="lang-rule-base" x1="212" y1="0" x2="{stack_w}" y2="0" gradientUnits="userSpaceOnUse">\n'
        f'      <stop offset="0%" stop-color="{c["rule"]}" stop-opacity="0.95" />\n'
        f'      <stop offset="100%" stop-color="{c["rule"]}" stop-opacity="0" />\n'
        f"    </linearGradient>\n"
        f'    <linearGradient id="lang-mask-grad" x1="212" y1="0" x2="{stack_w}" y2="0" gradientUnits="userSpaceOnUse">\n'
        f'      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="1" />\n'
        f'      <stop offset="85%" stop-color="#FFFFFF" stop-opacity="0.5" />\n'
        f'      <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0" />\n'
        f"    </linearGradient>\n"
        f'    <mask id="lang-mask">\n'
        f'      <rect x="212" y="90" width="{stack_w - 212}" height="8" fill="url(#lang-mask-grad)" />\n'
        f"    </mask>\n"
        f'    <linearGradient id="lang-sheen" x1="-100" y1="0" x2="-10" y2="0" gradientUnits="userSpaceOnUse">\n'
        f"      {s_stops}\n"
        f'      <animate attributeName="x1" values="-100;254;254" keyTimes="0;0.24;1" calcMode="spline" keySplines="0.42 0 0.2 1;0 0 1 1" dur="6.4s" begin="1.5s" repeatCount="indefinite" />\n'
        f'      <animate attributeName="x2" values="-10;344;344" keyTimes="0;0.24;1" calcMode="spline" keySplines="0.42 0 0.2 1;0 0 1 1" dur="6.4s" begin="1.5s" repeatCount="indefinite" />\n'
        f"    </linearGradient>\n"
        f'    <linearGradient id="lang-rule-pulse" x1="158" y1="0" x2="212" y2="0" gradientUnits="userSpaceOnUse">\n'
        f"      {p_stops}\n"
        f'      <animate attributeName="x1" values="158;158;{stack_w};{stack_w}" keyTimes="0;0.19;0.38;1" calcMode="spline" keySplines="0 0 1 1;0.25 0.1 0.25 1;0 0 1 1" dur="6.4s" begin="1.5s" repeatCount="indefinite" />\n'
        f'      <animate attributeName="x2" values="212;212;{stack_w + 54};{stack_w + 54}" keyTimes="0;0.19;0.38;1" calcMode="spline" keySplines="0 0 1 1;0.25 0.1 0.25 1;0 0 1 1" dur="6.4s" begin="1.5s" repeatCount="indefinite" />\n'
        f"    </linearGradient>\n"
        f'    <linearGradient id="v-div" x1="{divider_x}" y1="16" x2="{divider_x}" y2="{h - 16}" gradientUnits="userSpaceOnUse">\n'
        f'      <stop offset="0%" stop-color="{c["divider"]}" stop-opacity="0" />\n'
        f'      <stop offset="18%" stop-color="{c["divider"]}" stop-opacity="1" />\n'
        f'      <stop offset="82%" stop-color="{c["divider"]}" stop-opacity="1" />\n'
        f'      <stop offset="100%" stop-color="{c["divider"]}" stop-opacity="0" />\n'
        f"    </linearGradient>\n"
        f'    <radialGradient id="ring-glow" cx="0" cy="0" r="14" gradientUnits="userSpaceOnUse">\n'
        f'      <stop offset="0%" stop-color="{c["title"]}" stop-opacity="{ring_glow_op}" />\n'
        f'      <stop offset="100%" stop-color="{c["title"]}" stop-opacity="0" />\n'
        f"    </radialGradient>\n"
        f'    <clipPath id="bar-clip">\n'
        f'      <rect x="{right_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="3.5" />\n'
        f"    </clipPath>\n"
        f"    <style>\n"
        f"      @media (prefers-reduced-motion: reduce) {{\n"
        f"        .fx-motion {{ display: none; }}\n"
        f"      }}\n"
        f"    </style>\n"
        f"  </defs>\n"
        f'  <g transform="translate(0, 15)">\n'
        f'    <rect x="1" y="1.5" width="12" height="8.25" rx="1.8" fill="#EE827C" fill-opacity="{icon_fill_op}" stroke="{c["title"]}" stroke-width="1.3" />\n'
        f'    <path d="M4.8 12.25h4.4M7 9.75v2.5" stroke="{c["title"]}" stroke-width="1.3" stroke-linecap="round" />\n'
        f'    <path d="M4 5.75h2.6" stroke="{c["title"]}" stroke-width="1.15" stroke-linecap="round" opacity="0.85">\n'
        f'      <animate attributeName="opacity" values="0.3;1;0.3" dur="2.8s" repeatCount="indefinite" calcMode="spline" keySplines="0.45 0 0.55 1;0.45 0 0.55 1" />\n'
        f"    </path>\n"
        f"  </g>\n"
        f'  <text x="22" y="26" fill="url(#os-sheen)" font-family="ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, \'Liberation Mono\', monospace" font-size="12" font-weight="500" letter-spacing="1.2">OPERATING SYSTEMS</text>\n'
        f'  <line x1="178" y1="22" x2="{stack_w}" y2="22" stroke="url(#os-rule-base)" stroke-width="1" />{halo_os}\n'
        f'  <line class="fx-motion" x1="178" y1="22" x2="{stack_w}" y2="22" stroke="url(#os-rule-pulse)" stroke-width="1.2" mask="url(#os-mask)" />\n'
        f"{os_pills}\n"
        f'  <g transform="translate(0, 87)">\n'
        f'    <path d="M4.5 3.6L1.4 7 4.5 10.4M9.5 3.6L12.6 7 9.5 10.4" stroke="{c["title"]}" stroke-width="1.35" stroke-linecap="round" stroke-linejoin="round" />\n'
        f'    <path d="M8.1 2.5L5.9 11.5" stroke="{c["title"]}" stroke-opacity="0.7" stroke-width="1.3" stroke-linecap="round">\n'
        f'      <animate attributeName="stroke-opacity" values="0.5;1;0.5;0.5" keyTimes="0;0.05;0.14;1" dur="6.4s" begin="1.5s" repeatCount="indefinite" />\n'
        f'      <animate attributeName="stroke" values="{c["title"]};{c["title_peak"]};{c["title"]};{c["title"]}" keyTimes="0;0.05;0.14;1" dur="6.4s" begin="1.5s" repeatCount="indefinite" />\n'
        f"    </path>\n"
        f"  </g>\n"
        f'  <text x="22" y="98" fill="url(#lang-sheen)" font-family="ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, \'Liberation Mono\', monospace" font-size="12" font-weight="500" letter-spacing="1.2">PROGRAMMING LANGUAGES</text>\n'
        f'  <line x1="212" y1="94" x2="{stack_w}" y2="94" stroke="url(#lang-rule-base)" stroke-width="1" />{halo_lang}\n'
        f'  <line class="fx-motion" x1="212" y1="94" x2="{stack_w}" y2="94" stroke="url(#lang-rule-pulse)" stroke-width="1.2" mask="url(#lang-mask)" />\n'
        f"{lang_pills}\n"
        f'  <g transform="translate({card_x}, 0)">\n'
        f'    <rect x="0.5" y="0.5" width="{card_w - 1}" height="{h - 1}" rx="12" fill="{c["bg"]}" stroke="{c["border"]}" stroke-width="1" />\n'
        f'    <line x1="14" y1="1.25" x2="{card_w - 14}" y2="1.25" stroke="#FFFFFF" stroke-opacity="{top_hilite_op}" stroke-width="0.75" />\n'
        f'    <line x1="{divider_x}" y1="16" x2="{divider_x}" y2="{h - 16}" stroke="url(#v-div)" stroke-width="1" />\n'
        f'    <g transform="translate({pad_x}, 16.5)" fill="none" stroke="{c["title"]}" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round">\n'
        f'      <path d="M1.5 9L4.2 6.2L6.6 8L10 3.2" />\n'
        f'      <path d="M7.6 3.2H10V5.6" />\n'
        f"    </g>\n"
        f'    <text x="{pad_x + 17}" y="26" fill="{c["title"]}" font-family="ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, \'Liberation Mono\', monospace" font-size="10.5" font-weight="600" letter-spacing="1.1">GITHUB STATS</text>\n'
        f'    <g transform="translate({ring_cx:g}, {ring_cy:g})">\n'
        f'      <circle cx="0" cy="0" r="14" fill="url(#ring-glow)" />\n'
        f'      <circle cx="0" cy="0" r="{ring_r:g}" stroke="{c["ring_track"]}" stroke-width="2.2" />\n'
        f'      <circle cx="0" cy="0" r="{ring_r:g}" stroke="{c["title"]}" stroke-width="2.2" stroke-linecap="round" stroke-dasharray="{circumference:.2f}" stroke-dashoffset="{dash_offset:.2f}" transform="rotate(-90)">\n'
        f'        <animate attributeName="stroke-dashoffset" from="{circumference:.2f}" to="{dash_offset:.2f}" dur="0.85s" fill="freeze" calcMode="spline" keySplines="0.22 1 0.36 1" />\n'
        f"      </circle>\n"
        f'      <text x="0" y="{ring_text_y}" fill="{c["value"]}" text-anchor="middle" font-family="ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, \'Liberation Mono\', monospace" font-size="{ring_font_size}" font-weight="700">{html.escape(level)}</text>\n'
        f"    </g>\n"
        f"{rows_block}\n"
        f'    <g transform="translate({right_x}, 16.5)" fill="none" stroke="{c["title"]}" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round">\n'
        f'      <path d="M3.8 3L1.1 5.8L3.8 8.6M7.8 3L10.5 5.8L7.8 8.6" />\n'
        f'      <path d="M6.5 2.1L5.1 9.5" stroke-opacity="0.7" />\n'
        f"    </g>\n"
        f'    <text x="{right_x + 17}" y="26" fill="{c["title"]}" font-family="ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, \'Liberation Mono\', monospace" font-size="10.5" font-weight="600" letter-spacing="1.1">TOP LANGUAGES</text>\n'
        f'    <text x="{right_end}" y="25.5" fill="{c["muted"]}" text-anchor="end" font-family="ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, \'Liberation Mono\', monospace" font-size="9.5" font-weight="500" letter-spacing="0.6">{html.escape(meta_text)}</text>\n'
        f'    <g clip-path="url(#bar-clip)">\n'
        f"{bars_block}\n"
        f"    </g>\n"
        f"{legend_block}\n"
        f"  </g>\n"
        f"</svg>\n"
    )


def write_cards(
    stats: ProfileStats, *, output_dir: str | Path = DEFAULT_OUTPUT_DIR
) -> bool:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    targets = [
        (out / "overview-dark.svg", render_overview_svg(stats, theme="dark")),
        (out / "overview-light.svg", render_overview_svg(stats, theme="light")),
    ]
    changed = False
    for path, content in targets:
        existing = path.read_text(encoding="utf-8") if path.exists() else None
        if existing != content:
            path.write_text(content, encoding="utf-8")
            changed = True
    return changed


def main() -> None:
    username = os.environ.get("GITHUB_USERNAME", DEFAULT_USERNAME)
    token = os.environ.get("STATS_TOKEN") or os.environ.get("GITHUB_TOKEN")
    output_dir = os.environ.get("CARDS_OUTPUT_DIR", DEFAULT_OUTPUT_DIR)

    stats = fetch_github_stats(username, token)
    changed = write_cards(stats, output_dir=output_dir)
    summary = (
        f"stars={stats.stars} commits={stats.commits} prs={stats.prs} "
        f"issues={stats.issues} contributed={stats.contributed_to} "
        f"repos={stats.public_repos} langs={len(stats.languages)}"
    )
    if changed:
        print(f"[github-stats] updated cards in {output_dir} ({summary})", flush=True)
    else:
        print(f"[github-stats] cards unchanged ({summary})", flush=True)


if __name__ == "__main__":
    main()
