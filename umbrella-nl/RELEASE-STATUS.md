# Umbrella NL release status

Last verified staging build: **6.8.19**

- Original Umbrella add-on ID: `plugin.video.umbrella`
- Upstream Umbrella version: `6.8.04`
- Dutch override entries: `611`
- Previously empty Dutch translation fields populated by the build: `658`
- Stale override entries: `0`
- Untranslated upstream entries not covered by an override: `0`
- Placeholder mismatches: `0`
- Successful staging workflow: https://github.com/richardwesterhuis1986-hue/plugin.video.nova/actions/runs/50882494061

The latest build passed all 13 unit tests, the translation audit, audit-counter assertions, XML/metadata validation, install-package integrity checks, GPL source-package checks, artifact upload and private staging publication.

All 610 untranslated entries in the upstream Dutch PO are covered by explicit overrides. Four brand/product names (Simkl, Umbrella and Arctic Fuse) are intentionally kept in their original form, not left as missing translations.

The source ZIP now contains the complete localized add-on source, the upstream GPL license, the translation override data and the build/audit/test scripts needed to reproduce the localized package.

The public destination `richardwesterhuis1986-hue/umbrella-nl-repository` exists and is public. It currently has the landing-page README on `main`; it does not yet have the production `gh-pages` branch. The scheduled workflow is now also present on the default `main` branch, so GitHub's daily schedule will run. The job still explicitly checks out `umbrella-nl-development` for current translation/build code. Its default-branch execution passed; external public publishing was safely skipped because the destination token is not configured.

To activate public deployment:
- Repository variable `UMBRELLA_NL_PUBLIC_REPOSITORY=richardwesterhuis1986-hue/umbrella-nl-repository`
- Repository secret `UMBRELLA_NL_PUBLIC_REPOSITORY_TOKEN`, a fine-grained credential scoped only to that destination repository with Contents read/write.

After the variable and secret are configured, trigger the workflow and enable GitHub Pages in the public destination using branch `gh-pages`, folder `/`.

Keep `plugin.video.nova` private. Do not enable public Pages on that private project repository.
