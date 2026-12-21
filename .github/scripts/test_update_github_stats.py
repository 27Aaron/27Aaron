import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch

from update_github_stats import (
    ProfileStats,
    aggregate_languages,
    calculate_rank,
    fetch_github_stats,
    format_compact,
    render_overview_svg,
    write_cards,
)


class FakeGraphQLResponse:
    def __init__(self, payload: dict):
        self._body = json.dumps(payload).encode("utf-8")

    def read(self) -> bytes:
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


class UpdateGitHubStatsTests(unittest.TestCase):
    def test_format_compact(self):
        self.assertEqual(format_compact(99), "99")
        self.assertEqual(format_compact(999), "999")
        self.assertEqual(format_compact(1000), "1k")
        self.assertEqual(format_compact(1621), "1.6k")
        self.assertEqual(format_compact(14091), "14.1k")
        self.assertEqual(format_compact(2_000_000), "2M")

    def test_calculate_rank(self):
        high_level, high_pct = calculate_rank(
            commits=12000, prs=1500, issues=100, stars=100, contributed_to=25
        )
        low_level, low_pct = calculate_rank(
            commits=5, prs=0, issues=0, stars=0, contributed_to=0
        )
        self.assertIn(high_level, ("S", "A+", "A"))
        self.assertLess(high_pct, low_pct)
        self.assertIn(low_level, ("C", "C+"))

    def test_aggregate_languages_groups_tail_into_other(self):
        raw = {
            "Rust": 500,
            "TypeScript": 300,
            "Go": 100,
            "Python": 50,
            "Nix": 20,
            "Shell": 15,
            "CSS": 10,
            "HTML": 3,
            "Just": 2,
        }
        shares = aggregate_languages(raw, max_items=7)
        self.assertEqual(len(shares), 8)
        self.assertEqual(shares[0].name, "Rust")
        self.assertAlmostEqual(shares[0].percent, 50.0)
        self.assertEqual(shares[-1].name, "Other")
        self.assertEqual(shares[-1].bytes_count, 5)
        self.assertAlmostEqual(sum(s.percent for s in shares), 100.0, places=5)

    def test_render_overview_svg_valid_xml_dark_and_light(self):
        stats = ProfileStats(
            username="27Aaron",
            stars=100,
            commits=14091,
            prs=1621,
            issues=101,
            contributed_to=29,
            public_repos=29,
            languages=aggregate_languages(
                {"Rust": 2400, "TypeScript": 1800, "Go": 600, "Nix": 200}
            ),
        )
        for theme in ("dark", "light"):
            svg = render_overview_svg(stats, theme=theme)
            ET.fromstring(svg)
            self.assertIn('width="832"', svg)
            self.assertIn("OPERATING SYSTEMS", svg)
            self.assertIn("PROGRAMMING LANGUAGES", svg)
            self.assertIn("GITHUB STATS", svg)
            self.assertIn("TOP LANGUAGES", svg)
            self.assertIn("14.1k", svg)
            self.assertIn("29 REPOS", svg)
            self.assertIn("Rust", svg)

    def test_write_cards_idempotent(self):
        stats = ProfileStats(
            username="27Aaron",
            stars=10,
            commits=500,
            prs=20,
            issues=5,
            contributed_to=4,
            public_repos=3,
            languages=aggregate_languages({"Rust": 100}),
        )
        with tempfile.TemporaryDirectory() as tmp:
            self.assertTrue(write_cards(stats, output_dir=tmp))
            self.assertFalse(write_cards(stats, output_dir=tmp))
            for fname in ("overview-dark.svg", "overview-light.svg"):
                self.assertTrue((Path(tmp) / fname).exists())

    def test_fetch_github_stats_paginates_and_sums_years(self):
        responses = iter(
            [
                FakeGraphQLResponse(
                    {
                        "data": {
                            "user": {
                                "repositories": {
                                    "pageInfo": {
                                        "hasNextPage": True,
                                        "endCursor": "c1",
                                    },
                                    "nodes": [
                                        {
                                            "stargazerCount": 40,
                                            "languages": {
                                                "edges": [
                                                    {
                                                        "size": 700,
                                                        "node": {"name": "Rust"},
                                                    }
                                                ]
                                            },
                                        }
                                    ],
                                },
                                "pullRequests": {"totalCount": 120},
                                "issues": {"totalCount": 15},
                                "repositoriesContributedTo": {"totalCount": 8},
                                "contributionsCollection": {
                                    "contributionYears": [2026, 2025],
                                    "totalCommitContributions": 100,
                                    "restrictedContributionsCount": 10,
                                },
                            }
                        }
                    }
                ),
                FakeGraphQLResponse(
                    {
                        "data": {
                            "user": {
                                "repositories": {
                                    "pageInfo": {
                                        "hasNextPage": False,
                                        "endCursor": None,
                                    },
                                    "nodes": [
                                        {
                                            "stargazerCount": 10,
                                            "languages": {
                                                "edges": [
                                                    {
                                                        "size": 300,
                                                        "node": {"name": "Go"},
                                                    }
                                                ]
                                            },
                                        }
                                    ],
                                },
                                "pullRequests": {"totalCount": 120},
                                "issues": {"totalCount": 15},
                                "repositoriesContributedTo": {"totalCount": 8},
                                "contributionsCollection": {
                                    "contributionYears": [2026, 2025],
                                    "totalCommitContributions": 100,
                                    "restrictedContributionsCount": 10,
                                },
                            }
                        }
                    }
                ),
                FakeGraphQLResponse(
                    {
                        "data": {
                            "user": {
                                "y2026": {
                                    "totalCommitContributions": 500,
                                    "restrictedContributionsCount": 50,
                                },
                                "y2025": {
                                    "totalCommitContributions": 200,
                                    "restrictedContributionsCount": 25,
                                },
                            }
                        }
                    }
                ),
            ]
        )

        with patch("urllib.request.urlopen", side_effect=lambda *_, **__: next(responses)):
            stats = fetch_github_stats("27Aaron", "fake-token")

        self.assertEqual(stats.stars, 50)
        self.assertEqual(stats.commits, 775)
        self.assertEqual(stats.prs, 120)
        self.assertEqual(stats.issues, 15)
        self.assertEqual(stats.contributed_to, 8)
        self.assertEqual(stats.public_repos, 2)
        self.assertEqual([l.name for l in stats.languages], ["Rust", "Go"])
        self.assertAlmostEqual(stats.languages[0].percent, 70.0)


if __name__ == "__main__":
    unittest.main()
