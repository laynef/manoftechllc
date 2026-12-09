#!/usr/bin/env python3
"""Rebuild catalog from local CSVs/ledgers/3D JSON + live public feeds, then push semantic changes to GitHub Pages."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
CATALOG_REL = "data/catalog.json"
LINKS_REL = "data/links.json"


def run(cmd: list[str], check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True, check=check)


def _semantic_digest(raw_json_text: str) -> str:
    try:
        obj = json.loads(raw_json_text)
    except Exception:
        return hashlib.sha256(raw_json_text.encode("utf-8", errors="ignore")).hexdigest()
    if isinstance(obj, dict):
        obj.pop("updatedAt", None)
    canonical = json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _head_text(rel_path: str) -> str | None:
    proc = run(["git", "show", f"HEAD:{rel_path}"], check=False)
    return proc.stdout if proc.returncode == 0 else None


def main() -> int:
    # Keep working tree clean with remote GitHub Actions commits first
    pull = run(["git", "pull", "--rebase", "--autostash", "origin", "main"], check=False)
    if pull.returncode != 0:
        print(pull.stdout, pull.stderr, file=sys.stderr)

    run([sys.executable, str(SCRIPTS / "build_catalog.py")])
    run([sys.executable, str(SCRIPTS / "sync_live_catalog.py")])

    cat_path = ROOT / CATALOG_REL
    head_cat = _head_text(CATALOG_REL)
    new_cat = cat_path.read_text(encoding="utf-8") if cat_path.exists() else ""
    cat_semantic_changed = head_cat is None or _semantic_digest(head_cat) != _semantic_digest(new_cat)

    # Restore timestamp-only catalog drift immediately so empty commits never happen
    if not cat_semantic_changed:
        run(["git", "checkout", "--", CATALOG_REL], check=False)
        status_other = run(
            ["git", "status", "--porcelain", "--", "data", "assets", "css", "js", "scripts", "*.html", "p", "go", "markets"],
            check=False,
        )
        if not status_other.stdout.strip():
            print("Real-time sync complete: catalog & assets already match origin/main.")
            return 0

    run([sys.executable, str(SCRIPTS / "build_pages.py")])

    # Also restore links.json if only updatedAt changed and nothing else changed
    links_path = ROOT / LINKS_REL
    head_links = _head_text(LINKS_REL)
    if head_links is not None and links_path.exists():
        if _semantic_digest(head_links) == _semantic_digest(links_path.read_text(encoding="utf-8")):
            run(["git", "checkout", "--", LINKS_REL], check=False)

    diff = run(
        [
            "git",
            "status",
            "--porcelain",
            "--",
            "data",
            "assets",
            "css",
            "js",
            "scripts",
            "*.html",
            "p",
            "go",
            "markets",
            "support",
            "privacy",
            "terms",
            "refunds",
            "sitemap.xml",
            "robots.txt",
        ]
    )
    changed_files = [line.strip() for line in diff.stdout.splitlines() if line.strip()]
    if not changed_files:
        print("Real-time sync complete: zero net changes to commit.")
        return 0

    run(
        [
            "git",
            "add",
            "data/catalog.json",
            "data/links.json",
            "assets",
            "css",
            "js",
            "scripts",
            "index.html",
            "404.html",
            "p",
            "go",
            "markets",
            "markets.html",
            "support",
            "support.html",
            "privacy",
            "privacy.html",
            "terms",
            "terms.html",
            "refunds",
            "refunds.html",
            "sitemap.xml",
            "robots.txt",
        ]
    )
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%MZ")
    commit = run(["git", "commit", "-m", f"Sync live product catalog ({ts})"], check=False)
    if commit.returncode == 0:
        push = run(["git", "push", "origin", "main"])
        print(push.stdout.strip() or f"Pushed live catalog update ({ts}) to GitHub Pages.")
    else:
        print("No net changes to commit.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
