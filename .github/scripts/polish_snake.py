"""Post-process generated contribution snake SVGs for reduced-motion support."""

from __future__ import annotations

import pathlib
import sys

REDUCED_MOTION_RULE = (
    "@media (prefers-reduced-motion: reduce)"
    "{*{animation-play-state:paused!important}}"
)

DEFAULT_FILES = (
    pathlib.Path("assets/snake/github-contribution-grid-snake-dark.svg"),
    pathlib.Path("assets/snake/github-contribution-grid-snake.svg"),
)


def polish_snake_svg(svg: str) -> str:
    """Inject a prefers-reduced-motion pause rule idempotently into the SVG."""
    if REDUCED_MOTION_RULE in svg:
        return svg
    if "<style>" not in svg:
        raise ValueError("Expected a <style> tag in generated snake SVG")
    return svg.replace("<style>", f"<style>{REDUCED_MOTION_RULE}", 1)


def polish_files(paths: tuple[pathlib.Path, ...] = DEFAULT_FILES) -> bool:
    """Update snake SVG files in place. Returns True if any file changed."""
    changed = False
    for path in paths:
        original = path.read_text(encoding="utf-8")
        updated = polish_snake_svg(original)
        if updated != original:
            path.write_text(updated, encoding="utf-8")
            changed = True
    return changed


def main(argv: list[str]) -> int:
    targets = tuple(pathlib.Path(p) for p in argv[1:]) if len(argv) > 1 else DEFAULT_FILES
    changed = polish_files(targets)
    status = "updated" if changed else "already up to date"
    print(f"[snake] {status} ({len(targets)} files)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
