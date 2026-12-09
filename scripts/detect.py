#!/usr/bin/env python3
"""Print the stable OpenCode releases detected on GitHub."""

import json

from opencode_release import load_releases, version_string


def main() -> None:
    releases = load_releases()
    print(
        json.dumps(
            {
                "releases": [version_string(version) for version in releases],
                "latest": version_string(releases[-1]) if releases else None,
            }
        )
    )


if __name__ == "__main__":
    main()
