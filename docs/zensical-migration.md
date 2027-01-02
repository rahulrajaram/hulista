# Material for MkDocs to Zensical Migration

Material for MkDocs prints an end-of-life notice for **May 5, 2027** and points
to [Zensical](https://zensical.org/docs/compatibility/mkdocs/migration/) as its
maintained successor (available on PyPI as `zensical>=0.1.8`, requiring Python
`>=3.11`).

## Status (2027-01-02)

Migrated ahead of EOL to native `zensical.toml` configuration.
`zensical build -f zensical.toml -c -s` builds all pages cleanly with zero
issues in ~0.31s (down from ~1.63s on MkDocs).

- `docs/requirements.txt` pins `zensical>=0.1.8`.
- `zensical.toml` replaces `mkdocs.yml` as the native project config.
- `Makefile` (`docs-build`, `docs-serve`) and `.github/workflows/docs.yml` run
  `zensical` directly against `zensical.toml`.

## Follow-Up (Optional)

1. Periodically verify rendered search modal, code copy buttons, and edit links
   on GitHub Pages after Zensical releases.
