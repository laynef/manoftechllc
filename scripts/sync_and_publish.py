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
REMOTE_URL = "https://github.com/laynef/manoftechllc.git"
SYNC_GIT_DIR = Path.home() / ".manoftechllc-sync" / "repo.git"
GIT_BIN = "/usr/bin/git" if Path("/usr/bin/git").exists() else "git"
LOCK_FILE = Path("/tmp/manoftechllc-catalog-sync.lock")


def _clean_env(*, for_git: bool = False) -> dict[str, str]:
    env = dict(os.environ)
    env["PATH"] = "/usr/bin:/bin:/usr/sbin:/sbin:/usr/local/bin:/opt/homebrew/bin"
    if Path("/etc/ssl/cert.pem").exists():
        env.setdefault("GIT_SSL_CAINFO", "/etc/ssl/cert.pem")
    if for_git:
        # Keep git index, refs, and packfiles outside iCloud Drive so Desktop eviction never corrupts pack/mmap state.
        env["GIT_DIR"] = str(SYNC_GIT_DIR)
        env["GIT_WORK_TREE"] = str(ROOT)
    return env


READONLY_GIT_CMDS = {"status", "diff", "show", "ls-files", "ls-tree", "log", "rev-parse", "rev-list"}


def _ensure_sync_git_dir() -> None:
    """Initialize and maintain the non-iCloud git metadata store paired with ROOT."""
    env = _clean_env()
    if not (SYNC_GIT_DIR / "HEAD").exists() or not (SYNC_GIT_DIR / "objects").is_dir():
        if SYNC_GIT_DIR.exists():
            import shutil

            shutil.rmtree(SYNC_GIT_DIR, ignore_errors=True)
        SYNC_GIT_DIR.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [GIT_BIN, "clone", "--bare", "--depth=1", REMOTE_URL, str(SYNC_GIT_DIR)],
            env=env,
            check=True,
        )
        subprocess.run([GIT_BIN, f"--git-dir={SYNC_GIT_DIR}", "symbolic-ref", "HEAD", "refs/heads/main"], env=env, check=False)
        subprocess.run([GIT_BIN, f"--git-dir={SYNC_GIT_DIR}", "read-tree", "HEAD"], env=env, check=False)
    subprocess.run([GIT_BIN, f"--git-dir={SYNC_GIT_DIR}", "config", "core.bare", "false"], env=env, check=False)
    subprocess.run([GIT_BIN, f"--git-dir={SYNC_GIT_DIR}", "config", "core.worktree", str(ROOT)], env=env, check=False)
    subprocess.run(
        [GIT_BIN, f"--git-dir={SYNC_GIT_DIR}", "config", "remote.origin.fetch", "+refs/heads/main:refs/remotes/origin/main"],
        env=env,
        check=False,
    )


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
        sub = ""
        norm_cmd = cmd

    attempts = 5 if is_git else 1
    proc: subprocess.CompletedProcess[str] | None = None
    cmd_env = _clean_env(for_git=is_git)
    for attempt in range(1, attempts + 1):
        proc = subprocess.run(norm_cmd, cwd=ROOT, env=cmd_env, text=True, capture_output=True, check=False)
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
                subprocess.run([GIT_BIN, "fetch", "--depth=2", "origin", "main"], cwd=ROOT, env=cmd_env, check=False)
                subprocess.run([GIT_BIN, "reset", "--soft", "FETCH_HEAD"], cwd=ROOT, env=cmd_env, check=False)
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


def _dataless_worktree_rels(scopes: list[str] | tuple[str, ...]) -> list[str]:
    """Scan scopes with os.lstat only so iCloud-evicted files can be excluded from git status/add without triggering mmap."""
    out: list[str] = []
    seen: set[str] = set()
    for s in scopes:
        if "*" in s or "?" in s:
            for p in ROOT.glob(s):
                if p.is_file() and _is_dataless(p):
                    rel = p.relative_to(ROOT).as_posix()
                    if rel not in seen:
                        seen.add(rel)
                        out.append(rel)
            continue
        target = ROOT / s
        if target.is_file():
            if _is_dataless(target) and s not in seen:
                seen.add(s)
                out.append(s)
            continue
        if target.is_dir():
            for dirpath, dirnames, filenames in os.walk(target):
                dirnames[:] = [d for d in dirnames if d not in (".git", "node_modules", "__pycache__")]
                base = Path(dirpath)
                for fn in filenames:
                    fp = base / fn
                    if _is_dataless(fp):
                        rel = fp.relative_to(ROOT).as_posix()
                        if rel not in seen:
                            seen.add(rel)
                            out.append(rel)
    return out


def _status_pathspecs(scopes: list[str]) -> list[str]:
    """Append :(exclude)<rel> pathspecs for any iCloud-evicted file so git never hits EDEADLK/SIGBUS."""
    dl = _dataless_worktree_rels(scopes)
    return [*scopes, *(f":(exclude){rel}" for rel in dl)]


def _ensure_materialized_dirs(rel_dirs: tuple[str, ...] = ("assets", "scripts", "js", "css", "data")) -> None:
    """Restore iCloud-evicted clean tracked files from the non-iCloud git object store before builds/git read them."""
    head_sizes: dict[str, int] = {}
    tree_proc = run(["git", "ls-tree", "-r", "-l", "HEAD", "--", *rel_dirs], check=False)
    if tree_proc.returncode == 0:
        for line in tree_proc.stdout.splitlines():
            if "\t" not in line:
                continue
            meta, rel = line.split("\t", 1)
            parts = meta.split()
            if len(parts) >= 4 and parts[3].isdigit():
                head_sizes[rel] = int(parts[3])

    git_env = _clean_env(for_git=True)
    for d in rel_dirs:
        base = ROOT / d
        if not base.exists():
            continue
        for dirpath, dirnames, filenames in os.walk(base):
            dirnames[:] = [dn for dn in dirnames if dn not in ("__pycache__", "node_modules")]
            dp = Path(dirpath)
            for fn in filenames:
                p = dp / fn
                if not _is_dataless(p):
                    continue
                try:
                    st_size = os.lstat(p).st_size
                except OSError:
                    continue
                rel = p.relative_to(ROOT).as_posix()
                if head_sizes.get(rel) == st_size:
                    head_blob = subprocess.run(
                        [GIT_BIN, "show", f"HEAD:{rel}"],
                        cwd=ROOT,
                        env=git_env,
                        capture_output=True,
                        check=False,
                    )
                    if head_blob.returncode == 0 and len(head_blob.stdout) == st_size:
                        p.unlink(missing_ok=True)
                        p.write_bytes(head_blob.stdout)
                        continue
                subprocess.run(["brctl", "download", str(p)], check=False)


def _collect_stageable_files(paths: list[str]) -> list[str]:
    """Return non-dataless changed or untracked relative file paths under the requested scopes."""
    proc = run(["git", "status", "--porcelain", "-z", "-uall", "--", *_status_pathspecs(paths)], check=False)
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
    """Remove orphaned index.lock files from crashed git runs."""
    for idx_lock in (SYNC_GIT_DIR / "index.lock", ROOT / ".git" / "index.lock"):
        if idx_lock.exists():
            try:
                age = time.time() - idx_lock.stat().st_mtime
            except OSError:
                age = 0
            if age >= max_age_sec:
                ps = subprocess.run(["pgrep", "-x", "git"], capture_output=True, text=True, check=False)
                if not ps.stdout.strip():
                    idx_lock.unlink(missing_ok=True)
                    print(f"Removed stale {idx_lock.name} (age {int(age)}s).", flush=True)


def _recover_unmerged_index() -> None:
    """Clear leftover rebase/merge/unmerged index states before syncing and rebuilding."""
    if (SYNC_GIT_DIR / "rebase-merge").exists() or (SYNC_GIT_DIR / "rebase-apply").exists():
        run(["git", "rebase", "--abort"], check=False)
    unmerged = run(["git", "diff", "--name-only", "--diff-filter=U"], check=False)
    if unmerged.stdout.strip():
        run(["git", "reset", "--mixed", "HEAD"], check=False)
        print("Recovered leftover unmerged index state cleanly.", flush=True)


def _repair_broken_git_metadata() -> None:
    """Ensure CNAME and local repo metadata files remain non-empty."""
    _ensure_sync_git_dir()
    git_dir = ROOT / ".git"
    if git_dir.is_dir():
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
        }
        for path, content in defaults.items():
            if not path.exists() or _needs_repair(path):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.unlink(missing_ok=True)
                path.write_text(content, encoding="utf-8")

    cname = ROOT / "CNAME"
    if not cname.exists() or _is_dataless(cname):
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
    _ensure_materialized_dirs()

    # Keep SYNC_GIT_DIR aligned with origin/main without tripping over iCloud files
    fetch = run(["git", "fetch", "--depth=2", "origin", "main"], check=False)
    if fetch.returncode == 0:
        head_sha = run(["git", "rev-parse", "HEAD"], check=False).stdout.strip()
        fetch_sha = run(["git", "rev-parse", "FETCH_HEAD"], check=False).stdout.strip()
        if fetch_sha and head_sha != fetch_sha:
            ff = run(["git", "merge", "--ff-only", "FETCH_HEAD"], check=False)
            if ff.returncode != 0:
                run(["git", "reset", "--soft", fetch_sha], check=False)

    run([sys.executable, str(SCRIPTS / "build_catalog.py")])
    run([sys.executable, str(SCRIPTS / "sync_live_catalog.py")])

    cat_path = ROOT / CATALOG_REL
    head_cat = _head_text(CATALOG_REL)
    new_cat = cat_path.read_text(encoding="utf-8") if cat_path.exists() else ""
    cat_semantic_changed = head_cat is None or _semantic_digest(head_cat) != _semantic_digest(new_cat)

    # Restore timestamp-only catalog drift immediately so empty commits never happen
    if not cat_semantic_changed:
        run(["git", "checkout", "--", CATALOG_REL], check=False)
        other_scopes = _status_pathspecs(["data", "assets", "css", "js", "scripts", "*.html", "p", "go", "markets"])
        status_other = run(["git", "status", "--porcelain", "--", *other_scopes], check=False)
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

    diff_scopes = _status_pathspecs(
        [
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
    diff = run(["git", "status", "--porcelain", "--", *diff_scopes])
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
