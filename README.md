# opencode-conda
Independent repository that publishes [OpenCode](https://github.com/anomalyco/opencode) releases to the public `https://anaconda.org/maxrossello` channel as the `opencode` conda package.

## Version rules

- only releases with **major >= 2** are published; drafts and prereleases are excluded;
- for each major, **the two most recent versions** are kept on the channel; older ones are removed.

## Installation and usage

Do not clone this repo. Use [pixi](https://pixi.prefix.dev/latest/installation/) instead.

```bash
pixi global install maxrossello:opencode
```

## Updates

```bash
pixi global update
```
