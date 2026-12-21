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
        "eyebrow": "#949499",
        "label": "#A1A1AA",
        "value": "#F2F2F4",
        "muted": "#71717A",
        "icon": "#F2B582",
        "ring": "#EE827C",
        "ring_track": "#2C2C30",
        "divider": "#27272B",
        "other": "#52525B",
    },
    "light": {
        "bg": "#F7F2EE",
        "border": "#E4DCD4",
        "title": "#CE514F",
        "eyebrow": "#7C746E",
        "label": "#6E686A",
        "value": "#222022",
        "muted": "#8C837C",
        "icon": "#D9625D",
        "ring": "#EE827C",
        "ring_track": "#E6DDD5",
        "divider": "#E8E0D8",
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


def render_overview_svg(stats: ProfileStats, *, theme: str = "dark") -> str:
    if theme not in CARD_THEMES:
        raise ValueError(f"Unsupported theme: {theme}")

    c = CARD_THEMES[theme]
    w, h = 510, 148
    divider_x = 216
    left_end = 200

    # Left panel: GitHub Stats + mini watch-dial rank ring in header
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
    ring_cx, ring_cy = 189.5, 22.5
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
            f'  <g transform="translate(16, {y - 8.7:.1f})" fill="none" stroke="{c["icon"]}" '
            f'color="{c["icon"]}" stroke-width="1.2" stroke-linecap="round" stroke-linejoin="round">\n'
            f"    {icon_svg}\n"
            f"  </g>\n"
            f'  <text x="33" y="{y}" fill="{c["label"]}" font-family="-apple-system, BlinkMacSystemFont, \'Segoe UI\', Helvetica, Arial, sans-serif" '
            f'font-size="11" font-weight="500">{html.escape(label)}</text>\n'
            f'  <text x="{left_end}" y="{y}" fill="{c["value"]}" text-anchor="end" '
            f'font-family="ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, \'Liberation Mono\', monospace" '
            f'font-size="11" font-weight="600">{html.escape(value)}</text>'
        )

    # Right panel: Top Languages (wider 260px bar + generous 24px column gutter)
    right_x = 234
    right_end = w - 16
    bar_w = right_end - right_x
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
                f'    <rect x="{cursor_x:.2f}" y="{bar_y}" width="{seg_w:.2f}" '
                f'height="{bar_h}" rx="1.2" fill="{fill}" />'
            )
            cursor_x += seg_w + gap
    else:
        bar_segments.append(
            f'    <rect x="{right_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" '
            f'rx="3.5" fill="{c["ring_track"]}" />'
        )

    legend_parts: list[str] = []
    cols = 2
    rows_per_col = 4
    col_gutter = 24.0
    col_widths = (124.0, bar_w - 124.0 - col_gutter)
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
            f'  <circle cx="{x + 3:.1f}" cy="{y - 3.6:.1f}" r="3" fill="{fill}" />\n'
            f'  <text x="{x + 11:.1f}" y="{y}" fill="{c["value"]}" '
            f'font-family="-apple-system, BlinkMacSystemFont, \'Segoe UI\', Helvetica, Arial, sans-serif" '
            f'font-size="10.5" font-weight="500">{html.escape(item.name)}</text>\n'
            f'  <text x="{val_x:.1f}" y="{y}" fill="{c["eyebrow"]}" text-anchor="end" '
            f'font-family="ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, \'Liberation Mono\', monospace" '
            f'font-size="10" font-weight="500">{pct_text}</text>'
        )

    rows_block = "\n".join(row_parts)
    bars_block = "\n".join(bar_segments)
    legend_block = "\n".join(legend_parts)
    meta_text = f"{stats.public_repos} REPOS"
    top_hilite_op = "0.05" if theme == "dark" else "0.65"

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        f'viewBox="0 0 {w} {h}" fill="none" role="img" aria-label="GitHub Stats and Top Languages">\n'
        f"  <title>GitHub Stats and Top Languages</title>\n"
        f"  <defs>\n"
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
        f"  </defs>\n"
        f'  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="12" '
        f'fill="{c["bg"]}" stroke="{c["border"]}" stroke-width="1" />\n'
        f'  <line x1="14" y1="1.25" x2="{w - 14}" y2="1.25" stroke="#FFFFFF" stroke-opacity="{top_hilite_op}" stroke-width="0.75" />\n'
        f'  <line x1="{divider_x}" y1="16" x2="{divider_x}" y2="{h - 16}" stroke="url(#v-div)" stroke-width="1" />\n'
        f'  <g transform="translate(16, 16.5)" fill="none" stroke="{c["title"]}" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round">\n'
        f'    <path d="M1.5 9L4.2 6.2L6.6 8L10 3.2" />\n'
        f'    <path d="M7.6 3.2H10V5.6" />\n'
        f"  </g>\n"
        f'  <text x="33" y="26" fill="{c["title"]}" '
        f'font-family="ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, \'Liberation Mono\', monospace" '
        f'font-size="10.5" font-weight="600" letter-spacing="1.1">GITHUB STATS</text>\n'
        f'  <g transform="translate({ring_cx:g}, {ring_cy:g})">\n'
        f'    <circle cx="0" cy="0" r="14" fill="url(#ring-glow)" />\n'
        f'    <circle cx="0" cy="0" r="{ring_r:g}" stroke="{c["ring_track"]}" stroke-width="2.2" />\n'
        f'    <circle cx="0" cy="0" r="{ring_r:g}" stroke="{c["title"]}" stroke-width="2.2" '
        f'stroke-linecap="round" stroke-dasharray="{circumference:.2f}" '
        f'stroke-dashoffset="{dash_offset:.2f}" transform="rotate(-90)">\n'
        f'      <animate attributeName="stroke-dashoffset" from="{circumference:.2f}" to="{dash_offset:.2f}" dur="0.85s" fill="freeze" calcMode="spline" keySplines="0.22 1 0.36 1" />\n'
        f"    </circle>\n"
        f'    <text x="0" y="{ring_text_y}" fill="{c["value"]}" text-anchor="middle" '
        f'font-family="ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, \'Liberation Mono\', monospace" '
        f'font-size="{ring_font_size}" font-weight="700">{html.escape(level)}</text>\n'
        f"  </g>\n"
        f"{rows_block}\n"
        f'  <g transform="translate({right_x}, 16.5)" fill="none" stroke="{c["title"]}" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round">\n'
        f'    <path d="M3.8 3L1.1 5.8L3.8 8.6M7.8 3L10.5 5.8L7.8 8.6" />\n'
        f'    <path d="M6.5 2.1L5.1 9.5" stroke-opacity="0.7" />\n'
        f"  </g>\n"
        f'  <text x="{right_x + 17}" y="26" fill="{c["title"]}" '
        f'font-family="ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, \'Liberation Mono\', monospace" '
        f'font-size="10.5" font-weight="600" letter-spacing="1.1">TOP LANGUAGES</text>\n'
        f'  <text x="{right_end}" y="25.5" fill="{c["muted"]}" text-anchor="end" '
        f'font-family="ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, \'Liberation Mono\', monospace" '
        f'font-size="9.5" font-weight="500" letter-spacing="0.6">{html.escape(meta_text)}</text>\n'
        f'  <g clip-path="url(#bar-clip)">\n'
        f"{bars_block}\n"
        f"  </g>\n"
        f"{legend_block}\n"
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
