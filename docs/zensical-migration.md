# Material for MkDocs to Zensical Migration

Material for MkDocs prints an end-of-life notice for **May 5, 2027** and points
to [Zensical](https://zensical.org/docs/compatibility/mkdocs/migration/) as its
maintained successor (available on PyPI as `zensical>=0.1.8`, requiring Python
`>=3.11`).

## Status (2027-01-01)

Migrated ahead of EOL. `zensical build -f mkdocs.yml -c -s` builds all pages
cleanly with zero issues in ~0.39s (down from ~1.63s on MkDocs), reusing the
existing `mkdocs.yml` configuration directly.

- `docs/requirements.txt` pins `zensical>=0.1.8`.
- `Makefile` (`docs-build`, `docs-serve`) and `.github/workflows/docs.yml` run
  `zensical` directly against `mkdocs.yml`.

## Follow-Up (Optional)

1. Convert `mkdocs.yml` to native `zensical.toml` if/when Zensical deprecates
   `mkdocs.yml` compatibility mode.
2. Periodically verify rendered search modal, code copy buttons, and edit links
   on GitHub Pages after Zensical releases.
