"""Opt-in fast-forward updates from the official repository (main branch).

Installs made from the old `chatgpt/desktop-offline` branch are moved onto
`main` automatically the first time they update.
"""
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REMOTE = "https://github.com/unknownleaves/lens-translator.git"
BRANCH = "main"
LEGACY_BRANCHES = ("chatgpt/desktop-offline",)
REF = "refs/remotes/lens-updater/main"


def git(*args, timeout=60):
    result = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True,
                            text=True, timeout=timeout, check=False,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip() or "Git command failed")
    return result.stdout.strip()


def check():
    current = git("rev-parse", "HEAD")
    branch = git("branch", "--show-current")
    if branch != BRANCH and branch not in LEGACY_BRANCHES:
        raise RuntimeError(f"Lens is on branch '{branch}'. Switch to '{BRANCH}' before updating.")
    git("fetch", "--no-tags", REMOTE, f"+refs/heads/{BRANCH}:{REF}")
    latest = git("rev-parse", REF)
    if current != latest:
        try:
            git("merge-base", "--is-ancestor", current, latest)
        except RuntimeError:
            raise RuntimeError("This copy of Lens has changes that aren't on GitHub, so it can't update "
                               "automatically. Run the Lens installer again to repair it.") from None
    return current, latest


def apply(expected):
    if git("status", "--porcelain", "--untracked-files=no"):
        raise RuntimeError("Local source changes detected; update stopped to protect your edits.")
    current, latest = check()
    if latest != expected:
        raise RuntimeError("A newer update appeared. Check again before installing.")
    if git("branch", "--show-current") != BRANCH:
        git("checkout", "-q", "-B", BRANCH, latest)   # one-time move from the old branch
    elif current != latest:
        git("merge", "--ff-only", latest)
    return latest
