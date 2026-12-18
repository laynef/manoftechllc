#!/usr/bin/env python3
"""Rebuild catalog from local CSVs/ledgers/3D JSON + live public feeds, then push semantic changes to GitHub Pages."""

from __future__ import annotations

import fcntl
import hashlib
import json
import os
import stat
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
CATALOG_REL = "data/catalog.json"
LINKS_REL = "data/links.json"
GIT_BIN = "/usr/bin/git" if Path("/usr/bin/git").exists() else "git"
LOCK_FILE = Path("/tmp/manoftechllc-catalog-sync.lock")


def _clean_env() -> dict[str, str]:
    env = dict(os.environ)
    env["PATH"] = "/usr/bin:/bin:/usr/sbin:/sbin:/usr/local/bin:/opt/homebrew/bin"
    if Path("/etc/ssl/cert.pem").exists():
        env.setdefault("GIT_SSL_CAINFO", "/etc/ssl/cert.pem")
    return env


READONLY_GIT_CMDS = {"status", "diff", "show", "ls-files", "log"}


def run(cmd: list[str], check: bool = True) -> subprocess.CompletedProcess[str]:
    is_git = bool(cmd and cmd[0] == "git")
    if is_git:
        sub = cmd[1] if len(cmd) > 1 else ""
        norm_cmd = (
            [GIT_BIN, "--no-optional-locks", *cmd[1:]]
            if sub in READONLY_GIT_CMDS and "--no-optional-locks" not in cmd
            else [GIT_BIN, *cmd[1:]]
        )
    else:
        norm_cmd = cmd

    attempts = 5 if is_git else 1
    proc: subprocess.CompletedProcess[str] | None = None
    for attempt in range(1, attempts + 1):
        proc = subprocess.run(norm_cmd, cwd=ROOT, env=_clean_env(), text=True, capture_output=True, check=False)
        if proc.returncode == 0:
            return proc
        err_text = f"{proc.stdout or ''}\n{proc.stderr or ''}"
        if is_git and proc.returncode == 128 and "index.lock" in err_text and attempt < attempts:
            _clear_stale_git_lock(max_age_sec=60)
            time.sleep(1.5 * attempt)
            continue
        if (
            is_git
            and sub == "push"
            and any(k in err_text.lower() for k in ("timeout", "unable to access", "connection", "ssl", "non-fast-forward"))
            and attempt < attempts
        ):
            if "non-fast-forward" in err_text.lower():
                subprocess.run([GIT_BIN, "pull", "--rebase", "origin", "main"], cwd=ROOT, env=_clean_env(), check=False)
            time.sleep(2.5 * attempt)
            continue
        break

    assert proc is not None
    if check and proc.returncode != 0:
        if proc.stdout:
            print(f"[cmd stdout] {norm_cmd}:\n{proc.stdout}", file=sys.stderr, flush=True)
        if proc.stderr:
            print(f"[cmd stderr] {norm_cmd}:\n{proc.stderr}", file=sys.stderr, flush=True)
        raise subprocess.CalledProcessError(proc.returncode, norm_cmd, output=proc.stdout, stderr=proc.stderr)
    return proc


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


def _is_dataless(p: Path) -> bool:
    """Return True if a macOS APFS file is iCloud-evicted (SF_DATALESS 0x40000000) and unsafe for synchronous git reads."""
    try:
        st = os.lstat(p)
        return bool(getattr(st, "st_flags", 0) & 0x40000000)
    except OSError:
        return False


def _ensure_materialized_dirs(rel_dirs: tuple[str, ...] = ("assets", "scripts", "js", "css")) -> None:
    """Restore any iCloud-evicted clean tracked files locally from git object store before builds read them."""
    for d in rel_dirs:
        base = ROOT / d
        if not base.exists():
            continue
        for p in base.rglob("*"):
            if p.is_file() and _is_dataless(p):
                rel = p.relative_to(ROOT).as_posix()
                dirty = subprocess.run(
                    [GIT_BIN, "--no-optional-locks", "status", "--porcelain", "--", rel],
                    cwd=ROOT,
                    env=_clean_env(),
                    text=True,
                    capture_output=True,
                    check=False,
                ).stdout.strip()
                head_blob = None if dirty else subprocess.run(
                    [GIT_BIN, "show", f"HEAD:{rel}"],
                    cwd=ROOT,
                    env=_clean_env(),
                    capture_output=True,
                    check=False,
                )
                if head_blob is not None and head_blob.returncode == 0 and head_blob.stdout:
                    p.unlink(missing_ok=True)
                    p.write_bytes(head_blob.stdout)
                else:
                    subprocess.run(["brctl", "download", str(p)], check=False)


def _collect_stageable_files(paths: list[str]) -> list[str]:
    """Return non-dataless changed or untracked relative file paths under the requested scopes."""
    proc = run(["git", "status", "--porcelain", "-z", "-uall", "--", *paths], check=False)
    if proc.returncode != 0:
        return paths
    tokens = proc.stdout.split("\0")
    out: list[str] = []
    idx = 0
    while idx < len(tokens):
        entry = tokens[idx]
        idx += 1
        if len(entry) < 4:
            continue
        code = entry[:2]
        rel = entry[3:]
        if code[0] in ("R", "C") and idx < len(tokens):
            orig = tokens[idx]
            idx += 1
            if orig:
                out.append(orig)
        full = ROOT / rel
        if _is_dataless(full):
            print(f"Skipping iCloud-evicted dataless file during staging: {rel}", flush=True)
            continue
        out.append(rel)
    return out


def _clear_stale_git_lock(max_age_sec: int = 120) -> None:
    """Remove orphaned .git/index.lock and unmerged index state from crashed git runs."""
    idx_lock = ROOT / ".git" / "index.lock"
    if idx_lock.exists():
        try:
            age = time.time() - idx_lock.stat().st_mtime
        except OSError:
            age = 0
        if age >= max_age_sec:
            ps = subprocess.run(["pgrep", "-x", "git"], capture_output=True, text=True, check=False)
            if not ps.stdout.strip():
                idx_lock.unlink(missing_ok=True)
                print(f"Removed stale .git/index.lock (age {int(age)}s).", flush=True)


def _recover_unmerged_index() -> None:
    """Clear leftover rebase/merge/unmerged index states before pulling and rebuilding."""
    if (ROOT / ".git" / "rebase-merge").exists() or (ROOT / ".git" / "rebase-apply").exists():
        run(["git", "rebase", "--abort"], check=False)
    unmerged = run(["git", "diff", "--name-only", "--diff-filter=U"], check=False)
    if unmerged.stdout.strip():
        run(["git", "reset", "--mixed", "HEAD"], check=False)
        print("Recovered leftover unmerged index state cleanly.", flush=True)


def _repair_broken_git_metadata() -> None:
    """Repair empty or iCloud-evicted git metadata stubs that break git before materialization."""
    git_dir = ROOT / ".git"
    if not git_dir.is_dir():
        return

    def _needs_repair(p: Path) -> bool:
        if _is_dataless(p):
            return True
        try:
            return p.exists() and p.is_file() and p.stat().st_size == 0
        except OSError:
            return True

    defaults = {
        git_dir / "HEAD": "ref: refs/heads/main\n",
        git_dir / "description": "Unnamed repository; edit this file 'description' to name the repository.\n",
        git_dir / "info" / "exclude": "# git ls-files --others --exclude-from=.git/info/exclude\n*~\n.[oa]\n",
        git_dir / "refs" / "remotes" / "origin" / "HEAD": "ref: refs/remotes/origin/main\n",
        git_dir / "config": (
            "[core]\n"
            "\trepositoryformatversion = 0\n"
            "\tfilemode = true\n"
            "\tbare = false\n"
            "\tlogallrefupdates = true\n"
            "\tignorecase = true\n"
            "\tprecomposeunicode = true\n"
            '[remote "origin"]\n'
            "\turl = https://github.com/laynef/manoftechllc.git\n"
            "\tfetch = +refs/heads/*:refs/remotes/origin/*\n"
            '[branch "main"]\n'
            '\tremote = origin\n'
            "\tmerge = refs/heads/main\n"
        ),
    }
    for path, content in defaults.items():
        if not path.exists() or _needs_repair(path):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.unlink(missing_ok=True)
            path.write_text(content, encoding="utf-8")

    hooks_dir = git_dir / "hooks"
    if hooks_dir.is_dir():
        for p in hooks_dir.glob("*.sample"):
            if _needs_repair(p):
                p.unlink(missing_ok=True)

    info_refs = git_dir / "info" / "refs"
    if info_refs.exists() and _needs_repair(info_refs):
        info_refs.unlink(missing_ok=True)

    cname = ROOT / "CNAME"
    if not cname.exists() or _needs_repair(cname):
        cname.unlink(missing_ok=True)
        cname.write_text("manoftechllc.com\n", encoding="utf-8")


def main() -> int:
    LOCK_FILE.parent.mkdir(parents=True, exist_ok=True)
    lock_fh = LOCK_FILE.open("w", encoding="utf-8")
    try:
        fcntl.flock(lock_fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print("Sync already running in another process; skipping overlapping trigger.")
        return 0

    _repair_broken_git_metadata()
    _clear_stale_git_lock()
    _recover_unmerged_index()

    # Keep working tree clean with remote commits first
    pull = run(["git", "pull", "--rebase", "--autostash", "origin", "main"], check=False)
    if pull.returncode != 0:
        print(pull.stdout, pull.stderr, file=sys.stderr)
        _recover_unmerged_index()

    _ensure_materialized_dirs()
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
            "merchant-feed.xml",
            "robots.txt",
            "llms.txt",
            "site.webmanifest",
        ]
    )
    changed_files = [
        line.strip()
        for line in diff.stdout.splitlines()
        if line.strip() and not _is_dataless(ROOT / line.strip()[2:].strip())
    ]
    if not changed_files:
        ahead = run(["git", "rev-list", "--count", "origin/main..HEAD"], check=False).stdout.strip()
        if ahead.isdigit() and int(ahead) > 0:
            push = run(["git", "push", "origin", "main"])
            print(push.stdout.strip() or f"Pushed {ahead} pending catalog commit(s) to GitHub Pages.")
            return 0
        print("Real-time sync complete: zero net changes to commit.")
        return 0

    stage_paths = [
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
        "merchant-feed.xml",
        "robots.txt",
        "llms.txt",
        "site.webmanifest",
    ]
    existing_or_tracked = [
        p
        for p in stage_paths
        if (ROOT / p).exists() or run(["git", "ls-files", "--", p], check=False).stdout.strip()
    ]
    if existing_or_tracked:
        stage_files = _collect_stageable_files(existing_or_tracked)
        for i in range(0, len(stage_files), 150):
            run(["git", "add", "-A", "--", *stage_files[i : i + 150]])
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
