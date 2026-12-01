# Releasing hulista

This repository already has the two core automation pieces needed for a public release:

- GitHub Pages deployment for docs via [`.github/workflows/docs.yml`](.github/workflows/docs.yml)
- Trusted Publishing to PyPI via [`.github/workflows/publish.yml`](.github/workflows/publish.yml)

## One-time repository setup

Before the first public release, confirm these settings in GitHub and PyPI:

1. Enable GitHub Pages for this repository and allow GitHub Actions to deploy it.
2. Create the `hulista` project on PyPI if you want to reserve the name ahead of time.
3. Configure PyPI Trusted Publishing for this repository and the `pypi` environment.
4. Protect the `pypi` environment if you want a manual approval gate before production publishing.

## Pre-release checklist

1. Make sure `CHANGELOG.md` reflects the release contents.
2. Confirm package versions are aligned across `pyproject.toml` files and any exported `__version__` constants.
3. Build and verify the docs locally:

```bash
python -m pip install -r docs/requirements.txt
make docs-build
```

4. Run the release gates:

```bash
make test
make coverage
make typecheck
make security
make deprecationcheck
make build
```

5. Sanity-check the umbrella package metadata:

```bash
python -m pip install -U build twine pkginfo
python scripts/build_hulista_dist.py
cd hulista
python -m twine check dist/*
```

## Production release

The production path is tag-driven. Pushing a tag that matches `v*` will publish the `hulista` distribution.

Recommended sequence:

1. Merge the release commit to `master`.
2. Create an annotated tag such as `v0.1.0`.
3. Push the tag.
4. Watch [`.github/workflows/publish.yml`](.github/workflows/publish.yml) complete for `hulista`.
5. Verify the live pages on PyPI and the docs site.

## Release model

This repo is currently released as a single public distribution:

- one changelog
- one release tag namespace
- one PyPI project: `hulista`

The monorepo package directories remain useful for development, testing, and source organization, but only `hulista` is published.
