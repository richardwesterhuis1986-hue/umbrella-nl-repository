# Umbrella NL release notes

## Current verified package

- Umbrella upstream version: 6.8.04
- Umbrella NL build version: 6.8.09
- Original add-on ID: plugin.video.umbrella
- Upstream source: https://github.com/umbrellaplug/umbrellaplug.github.io
- Upstream commit: d5c195e4506ca0d3ed6d47235a5039b2fbc83e89
- Dutch override entries maintained: 593
- Translation fields applied in the build: 640
- Stale override entries: 0

## Validated pipeline

The latest successful GitHub Actions run completed the following stages:
- Unit tests for translation parsing, placeholders, Kodi markup, metadata localization and versioning.
- Build of the original Umbrella add-on with the original add-on ID.
- XML parsing of the add-on and repository metadata.
- Verification that nl_NL and en_GB metadata is present.
- Verification of the GPL license in the add-on package.
- Verification of repository ZIP files and addons.xml MD5.
- Artifact upload and publication to the gh-pages branch.

## Deployment caveat

The static repository files exist on the gh-pages branch of the private project repository `plugin.video.nova`. That project repository must remain private. Do not enable public Pages on that repository. The intended public destination is a separate repository named `umbrella-nl-repository`, which must be created as a public empty repository before the publication workflow can push the installable repository there.
