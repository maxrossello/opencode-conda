# opencode-conda
Independent repository that publishes [OpenCode](https://github.com/anomalyco/opencode) releases to the public `https://anaconda.org/maxrossello` channel as the `opencode` conda package.

## How it works

The `.github/workflows/sync.yml` workflow runs every 12 hours (GitHub cron, UTC) and can also be started manually with `workflow_dispatch`. There is no trigger in the upstream repository: GitHub Actions only runs in the repository where the workflow file is committed, so new releases are detected by reading the public API `https://api.github.com/repos/anomalyco/opencode/releases`.

On each run:

1. `detect` (`pixi run detect`) lists the stable releases;
2. `publish` (`pixi run publish`) compares GitHub with `https://api.anaconda.org/package/maxrossello/opencode`, downloads the official archives to compute their SHA256 sums, updates the recipe and publishes with `pixi publish`. Versions already present are not rebuilt;
3. the workflow commits the updated recipe;
4. `prune` (`pixi run prune`) removes from the channel every file except the two most recent versions of each major.

## Version rules

- only releases with **major >= 2** are published; drafts and prereleases are excluded;
- for each major, **the two most recent versions** are kept on the channel; older ones are removed;
- versions older than the newest published one are never re-uploaded (otherwise pruning would be undone on every run);
- on an empty channel only the two most recent versions of each major are published, to avoid a huge bootstrap.

## Configuration

The GitHub repository needs the following secrets:

| Secret | Purpose |
|---|---|
| `ANACONDA_API_KEY` | token of the `maxrossello` account for uploads and file removal |
| `GITHUB_TOKEN` | provided automatically by the runner; only used to read releases without hitting rate limits |

`pixi publish` does not read `ANACONDA_API_KEY` directly: it looks up credentials only in pixi's auth store. The `setup-pixi` step stores the token there with `pixi auth login anaconda.org --conda-token ...` (inputs `auth-host` and `auth-conda-token`). The same `ANACONDA_API_KEY` environment variable is used by the Python scripts for the REST calls to `api.anaconda.org`, with the header `Authorization: token <token>`.

The `heartbeat.yml` workflow makes an empty commit every month: GitHub disables scheduled workflows after 60 days of repository inactivity and runs alone do not count as activity. The recipe update commits normally keep the clock reset anyway.

## Local commands

```bash
pixi install
pixi run detect
ANACONDA_API_KEY=... pixi run publish
ANACONDA_API_KEY=... pixi run prune
```