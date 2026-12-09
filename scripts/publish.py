#!/usr/bin/env python3
"""Publish every new OpenCode release to the anaconda.org channel."""

from opencode_release import (
    load_releases,
    pending_versions,
    publish_version,
    published_versions,
    version_string,
)


def main() -> int:
    releases = load_releases()
    published = published_versions()
    pending = pending_versions(releases, published)
    if not pending:
        print("publish: no new OpenCode releases")
        return 0
    print(
        f"publish: {len(pending)} version(s): "
        + ", ".join(version_string(version) for version in pending)
    )
    for version in pending:
        publish_version(version)
        print(f"publish: uploaded {version_string(version)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
