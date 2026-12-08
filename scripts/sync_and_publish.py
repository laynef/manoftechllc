#!/usr/bin/env python3
"""Rebuild catalog from local CSVs/3D JSON + live public feeds, then push changes to GitHub Pages."""

from __future__ import annotations

import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"


def run(cmd: list[str], check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True, check=check)


def main() -> int:
    # Keep working tree clean with remote GitHub Actions commits first
    pull = run(["git", "pull", "--rebase", "--autostash", "origin", "main"], check=False)
    if pull.returncode != 0:
        print(pull.stdout, pull.stderr, file=sys.stderr)

    run([sys.executable, str(SCRIPTS / "build_catalog.py")])
    run([sys.executable, str(SCRIPTS / "sync_live_catalog.py")])
    run([sys.executable, str(SCRIPTS / "build_pages.py")])

    diff = run(["git", "status", "--porcelain", "--", "data", "assets", "*.html", "p", "go", "markets", "support", "privacy", "terms", "refunds", "sitemap.xml", "robots.txt"])
    changed_files = [line.strip() for line in diff.stdout.splitlines() if line.strip()]

    # Only commit if actual catalog items/pages changed beyond just updatedAt timestamp
    status_all = run(["git", "diff", "--name-only"])
    meaningful = [f for f in status_all.stdout.splitlines() if f.strip()]
    if not changed_files and not meaningful:
        print("Local sync complete: everything is already up to date on origin/main.")
        return 0

    run(["git", "add", "data/catalog.json", "data/links.json", "assets", "index.html", "404.html", "p", "go", "markets", "markets.html", "support", "support.html", "privacy", "privacy.html", "terms", "terms.html", "refunds", "refunds.html", "sitemap.xml", "robots.txt"])
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%MZ")
    commit = run(["git", "commit", "-m", f"Sync live product catalog ({ts})"], check=False)
    if commit.returncode == 0:
        push = run(["git", "push", "origin", "main"])
        print(push.stdout.strip() or f"Pushed catalog update ({ts}) to GitHub Pages.")
    else:
        print("No net changes to commit.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
