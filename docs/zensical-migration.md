# Material for MkDocs to Zensical Migration Plan

Material for MkDocs prints an end-of-life notice for **May 5, 2027** and points
to [Zensical](https://zensical.org/docs/compatibility/mkdocs/migration/) as its
maintained successor (available on PyPI as `zensical>=0.1.8`, requiring Python
`>=3.11`).

## Scope & Current Usage

Our current `mkdocs.yml` uses only standard features supported by Zensical:

- Theme: `material` with `IBM Plex Sans` / `IBM Plex Mono`, `teal`/`amber` palette
- Features: `navigation.tabs`, `navigation.sections`, `navigation.top`,
  `content.code.copy`, `content.action.edit`
- Plugins: `search` only (no custom third-party plugins)
- Extensions: standard Python-Markdown + `pymdownx` extensions
- Custom CSS: `docs/stylesheets/extra.css`

## Migration Checklist (target: before May 2027)

1. Pin `zensical>=0.1.8` in a dedicated branch/PR and test building `site/`
   locally against the existing `mkdocs.yml` (Zensical supports reading
   `mkdocs.yml` directly during transition).
2. Verify visual parity for Home, Getting Started, Package Guide, Releasing,
   search modal, code copy buttons, and edit links.
3. Update `.github/workflows/docs.yml` and `Makefile` `docs-build`/`docs-serve`
   targets to use Zensical once parity is verified.
4. Remove `mkdocs`, `mkdocs-material`, and redundant pins from
   `docs/requirements.txt`.
5. Keep `strict` validation enabled so broken internal links fail CI.
