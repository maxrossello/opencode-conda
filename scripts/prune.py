#!/usr/bin/env python3
"""Keep only the two newest versions per major on the channel."""

import os
import sys
import urllib.error

from opencode_release import (
    ANACONDA_API,
    KEEP_PER_MAJOR,
    MIN_MAJOR,
    OWNER,
    PACKAGE,
    VERSION_RE,
    api_request,
    version_string,
)


def keep_versions(files: list[dict]) -> set[tuple[int, int, int]]:
    """Select the two highest versions of each supported major."""
    by_major: dict[int, set[tuple[int, int, int]]] = {}
    for item in files:
        match = VERSION_RE.match(item.get("version", ""))
        if match:
            version = tuple(int(part) for part in match.groups())
            by_major.setdefault(version[0], set()).add(version)
    keep: set[tuple[int, int, int]] = set()
    for major, versions in by_major.items():
        if major >= MIN_MAJOR:
            keep.update(sorted(versions, reverse=True)[:KEEP_PER_MAJOR])
    return keep


def remove_old_files(token: str) -> None:
    """Delete every file whose version is outside the retention window."""
    package = api_request(f"{ANACONDA_API}/package/{OWNER}/{PACKAGE}")
    files = package.get("files", [])
    keep = keep_versions(files)
    removed = []
    for item in files:
        match = VERSION_RE.match(item.get("version", ""))
        if not match:
            continue
        version = tuple(int(part) for part in match.groups())
        if version in keep:
            continue
        # The API expects the full basename, including the subdir prefix
        # (e.g. "noarch/opencode-2.4.6-h4616a5c_0.conda"), not just the filename.
        basename = item["basename"]
        url = (
            f"{ANACONDA_API}/dist/{OWNER}/{PACKAGE}/"
            f"{version_string(version)}/{basename}"
        )
        try:
            api_request(url, token=token, method="DELETE")
        except urllib.error.HTTPError as exc:
            print(
                f"prune: WARNING could not remove "
                f"{version_string(version)}/{basename}: "
                f"HTTP {exc.code} {exc.reason} ({url})",
                file=sys.stderr,
                flush=True,
            )
            raise
        removed.append(f"{version_string(version)}/{basename}")
    print(f"prune: kept {len(keep)} version(s), removed {len(removed)} file(s)")
    for name in removed:
        print(f"prune: removed {name}")


def main() -> int:
    token = os.environ.get("ANACONDA_API_KEY", "")
    if not token:
        raise SystemExit("prune: ANACONDA_API_KEY is required")
    remove_old_files(token)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
