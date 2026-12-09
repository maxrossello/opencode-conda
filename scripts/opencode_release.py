#!/usr/bin/env python3
"""Shared helpers for mirroring OpenCode releases into a conda channel."""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RECIPE = ROOT / "recipes" / "opencode" / "recipe.yaml"

RELEASES_URL = "https://api.github.com/repos/anomalyco/opencode/releases?per_page=100"
ANACONDA_API = "https://api.anaconda.org"
OWNER = "maxrossello"
PACKAGE = "opencode"
CHANNEL_URL = f"https://anaconda.org/{OWNER}"

# Only major 2 and newer are mirrored. For each major the two newest versions
# are retained on the channel; everything older is removed after publishing.
MIN_MAJOR = 2
KEEP_PER_MAJOR = 2

TAG_RE = re.compile(r"^v(\d+)\.(\d+)\.(\d+)$")
VERSION_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")
USER_AGENT = "opencode-conda/1.0"
BASE_URL = "https://opencode.ai/files/bin/{version}"
ARCHIVES = ("opencode-linux-x64.tar.gz", "opencode-windows-x64.zip")
PUBLISH_ATTEMPTS = 3


def version_string(version: tuple[int, int, int]) -> str:
    """Render a version tuple as a dotted string."""
    return ".".join(str(part) for part in version)


def api_request(url: str, token: str | None = None, method: str = "GET", timeout: int = 60):
    """Call a JSON API and return the decoded body, or None when empty."""
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    if token:
        headers["Authorization"] = f"token {token}"
    request = urllib.request.Request(url, headers=headers, method=method)
    with urllib.request.urlopen(request, timeout=timeout) as response:
        body = response.read().decode("utf-8", errors="replace")
    if not body:
        return None
    try:
        return json.loads(body)
    except json.JSONDecodeError:
        return body


def load_releases() -> list[tuple[int, int, int]]:
    """Return stable upstream versions from major 2 onward."""
    data = api_request(RELEASES_URL, os.environ.get("GITHUB_TOKEN"))
    versions = []
    for release in data:
        match = TAG_RE.match(release.get("tag_name", ""))
        if match and not release.get("draft") and not release.get("prerelease"):
            version = tuple(int(part) for part in match.groups())
            if version[0] >= MIN_MAJOR:
                versions.append(version)
    return sorted(set(versions))


def published_versions() -> list[tuple[int, int, int]]:
    """Return the versions currently present on the anaconda.org channel."""
    try:
        data = api_request(f"{ANACONDA_API}/package/{OWNER}/{PACKAGE}")
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return []
        raise
    versions = []
    for raw in data.get("versions", []):
        match = VERSION_RE.match(raw)
        if match:
            versions.append(tuple(int(part) for part in match.groups()))
    return sorted(set(versions))


def current_version() -> str:
    """Read the version currently pinned in the recipe."""
    match = re.search(
        r'(?m)^  version: "(\d+\.\d+\.\d+)"$', RECIPE.read_text(encoding="utf-8")
    )
    if not match:
        raise RuntimeError("OpenCode version not found in the recipe")
    return match.group(1)


def sha256_of(url: str) -> str:
    """Stream an upstream archive and return its SHA256."""
    digest = hashlib.sha256()
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=180) as response:
        while chunk := response.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def update_recipe(version: tuple[int, int, int], checksums: list[str]) -> None:
    """Replace the pinned version and the two source checksums in the recipe."""
    text = RECIPE.read_text(encoding="utf-8")
    text, count = re.subn(
        r'(?m)^  version: "\d+\.\d+\.\d+"$',
        f'  version: "{version_string(version)}"',
        text,
        count=1,
    )
    if count != 1:
        raise RuntimeError("recipe version line not found")
    checksums_iter = iter(checksums)

    def replace_sha(_match: re.Match) -> str:
        return f"    sha256: {next(checksums_iter)}"

    text, count = re.subn(r"(?m)^    sha256: [0-9a-f]{64}$", replace_sha, text)
    if count != len(ARCHIVES):
        raise RuntimeError(f"expected {len(ARCHIVES)} sha256 lines, found {count}")
    RECIPE.write_text(text, encoding="utf-8")


def pending_versions(
    releases: list[tuple[int, int, int]],
    published: list[tuple[int, int, int]],
) -> list[tuple[int, int, int]]:
    """Return the versions that still need an upload.

    Versions older than the newest published one are intentionally gone after
    pruning and must never be re-uploaded. On an empty channel we bootstrap only
    the newest KEEP_PER_MAJOR versions of each major.
    """
    releases = [version for version in releases if version[0] >= MIN_MAJOR]
    if published:
        latest = max(published)
        return sorted(version for version in releases if version > latest)
    result: list[tuple[int, int, int]] = []
    for major in sorted({version[0] for version in releases}):
        same_major = [version for version in releases if version[0] == major]
        result.extend(sorted(same_major, reverse=True)[:KEEP_PER_MAJOR])
    return sorted(result)


def publish_version(version: tuple[int, int, int]) -> None:
    """Update the recipe with fresh checksums and publish one version."""
    checksums = [
        sha256_of(BASE_URL.format(version=version_string(version)) + "/" + name)
        for name in ARCHIVES
    ]
    update_recipe(version, checksums)
    command = [
        "pixi",
        "publish",
        "--path",
        "recipes/opencode",
        "--target-channel",
        CHANNEL_URL,
        "--concurrent-downloads",
        "4",
    ]
    for attempt in range(1, PUBLISH_ATTEMPTS + 1):
        try:
            subprocess.run(command, cwd=ROOT, check=True)
            return
        except subprocess.CalledProcessError:
            if attempt == PUBLISH_ATTEMPTS:
                raise
            time.sleep(30 * attempt)
