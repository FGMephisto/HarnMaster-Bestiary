#!/usr/bin/env python3
"""Check upstream GitHub changes against upstream-tracking.json without downloading files.

Once an upstream ToastyGM module has been converted into an FGU db.xml, this script
reports new upstream commits and file diffs via the GitHub API so relevant changes
can be reflected selectively downstream without vendoring upstream/ files.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

TRACKING_FILENAME = "upstream-tracking.json"


def _github_headers(accept: str = "application/vnd.github+json") -> dict[str, str]:
    headers = {
        "Accept": accept,
        "User-Agent": "HarnMaster-FGU-Upstream-Checker/1.0",
    }
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def fetch_json(url: str) -> Any:
    req = urllib.request.Request(url, headers=_github_headers())
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_manifest_version(repo: str, ref: str, manifest_path: str) -> str:
    if not manifest_path:
        return "unknown"
    url = f"https://raw.githubusercontent.com/{repo}/{ref}/{manifest_path}"
    try:
        data = fetch_json(url)
        return str(data.get("version", "unknown"))
    except Exception:
        return "unknown"


def load_tracking(repo_root: Path) -> dict[str, Any]:
    tracking_path = repo_root / TRACKING_FILENAME
    if not tracking_path.exists():
        raise FileNotFoundError(f"Missing {tracking_path}")
    return json.loads(tracking_path.read_text(encoding="utf-8"))


def save_tracking(repo_root: Path, data: dict[str, Any]) -> None:
    tracking_path = repo_root / TRACKING_FILENAME
    tracking_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def matches_filters(filename: str, filter_paths: list[str]) -> bool:
    if not filter_paths:
        return True
    norm = filename.lstrip("/")
    return any(norm.startswith(p.lstrip("/")) for p in filter_paths)


def main() -> int:
    repo_root = Path(__file__).resolve().parent.parent

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--diff",
        action="store_true",
        help="Show unified patch for each changed file",
    )
    parser.add_argument(
        "--path",
        action="append",
        default=[],
        dest="filter_paths",
        help="Filter changed files by path prefix (repeatable)",
    )
    parser.add_argument(
        "--mark-synced",
        action="store_true",
        help="Update upstream-tracking.json to the current upstream HEAD without downloading files",
    )
    parser.add_argument(
        "--commit",
        default=None,
        help="Explicit commit SHA to record with --mark-synced (defaults to upstream branch HEAD)",
    )
    parser.add_argument(
        "--exit-code",
        action="store_true",
        help="Exit with code 1 when upstream has changes",
    )
    args = parser.parse_args()

    tracking = load_tracking(repo_root)
    repo = tracking["repo"]
    branch = tracking.get("branch", "main")
    base_sha = tracking["last_synced_commit"]
    base_ver = tracking.get("last_synced_version", "unknown")
    manifest_path = tracking.get("manifest_path", "module.json")

    compare_url = f"https://api.github.com/repos/{repo}/compare/{base_sha}...{branch}"
    try:
        cmp_data = fetch_json(compare_url)
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        print(f"Error querying GitHub API ({exc.code}): {compare_url}\n{body}", file=sys.stderr)
        return 2
    except urllib.error.URLError as exc:
        print(f"Network error querying GitHub API: {exc}", file=sys.stderr)
        return 2

    head_sha = cmp_data.get("commits", [{}])[-1].get("sha") if cmp_data.get("commits") else base_sha
    if not cmp_data.get("commits"):
        branch_data = fetch_json(f"https://api.github.com/repos/{repo}/branches/{branch}")
        head_sha = branch_data["commit"]["sha"]

    head_ver = fetch_manifest_version(repo, head_sha, manifest_path)
    status = cmp_data.get("status", "unknown")
    ahead_by = cmp_data.get("ahead_by", 0)

    print(f"Upstream repo: {repo} ({branch})")
    print(f"Tracked base:  v{base_ver} ({base_sha[:7]})")
    print(f"Upstream HEAD: v{head_ver} ({head_sha[:7]}) [{status}, +{ahead_by} commit(s)]")

    commits = cmp_data.get("commits", [])
    files = [f for f in cmp_data.get("files", []) if matches_filters(f.get("filename", ""), args.filter_paths)]

    has_changes = bool(commits) or bool(files)
    if not has_changes:
        print("Status: up to date (no upstream changes).")
        return 0

    print(f"Compare URL:   {cmp_data.get('html_url', '')}")

    if commits:
        print("\nNew upstream commits:")
        for c in commits:
            sha = c["sha"][:7]
            commit_obj = c.get("commit", {})
            date = commit_obj.get("committer", {}).get("date", "")[:10]
            subject = commit_obj.get("message", "").splitlines()[0]
            print(f"  {sha} {date} {subject}")

    if files:
        print("\nChanged upstream files:")
        for f in files:
            fstatus = f.get("status", "modified")
            fname = f.get("filename", "")
            adds = f.get("additions", 0)
            dels = f.get("deletions", 0)
            print(f"  [{fstatus:8}] {fname} (+{adds}/-{dels})")

        if args.diff:
            print("\nPatches:")
            for f in files:
                fname = f.get("filename", "")
                patch = f.get("patch")
                print(f"\n--- {fname} ({f.get('status', '')}) ---")
                if patch:
                    print(patch)
                else:
                    print(f"(Patch omitted by GitHub API — view at {f.get('blob_url', cmp_data.get('html_url', ''))})")
    elif args.filter_paths:
        print(f"\nNo changed files matching path filter(s): {', '.join(args.filter_paths)}")

    if args.mark_synced:
        new_sha = args.commit or head_sha
        new_ver = fetch_manifest_version(repo, new_sha, manifest_path)
        tracking["last_synced_commit"] = new_sha
        tracking["last_synced_version"] = new_ver
        save_tracking(repo_root, tracking)
        print(f"\nUpdated {TRACKING_FILENAME} -> v{new_ver} ({new_sha[:7]}). No upstream files downloaded.")
        return 0

    if args.exit_code and has_changes:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
