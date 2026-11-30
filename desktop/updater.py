"""Opt-in fast-forward updates from the official repository."""
import subprocess
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
REMOTE = "https://github.com/unknownleaves/lens-translator.git"
BRANCH = "chatgpt/desktop-offline"
REF = "refs/remotes/lens-updater/desktop-offline"

def git(*args, timeout=45):
    result = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True,
                            text=True, timeout=timeout, check=False,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip() or "Git command failed")
    return result.stdout.strip()

def check():
    current = git("rev-parse", "HEAD")
    branch = git("branch", "--show-current")
    if branch != BRANCH:
        raise RuntimeError("Switch to the official desktop branch before updating.")
    git("fetch", "--no-tags", REMOTE, f"refs/heads/{BRANCH}:{REF}")
    latest = git("rev-parse", REF)
    if current == latest:
        return current, latest
    git("merge-base", "--is-ancestor", current, latest)
    return current, latest

def apply(expected):
    if git("status", "--porcelain", "--untracked-files=no"):
        raise RuntimeError("Local source changes detected; update stopped to protect your edits.")
    current, latest = check()
    if latest != expected:
        raise RuntimeError("A newer update appeared. Check again before installing.")
    if current == latest:
        return latest
    git("merge", "--ff-only", latest)
    return latest
