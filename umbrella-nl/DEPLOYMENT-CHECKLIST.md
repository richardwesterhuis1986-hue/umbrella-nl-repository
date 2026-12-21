# Public deployment handoff

The private staging build is validated. The separate public destination has been created and is public.

## Confirmed public destination

- Owner: `richardwesterhuis1986-hue`
- Repository: `umbrella-nl-repository`
- Visibility: Public
- Current `main` branch contains the public landing page.
- The production `gh-pages` branch is not yet populated.

## Private project repository settings

In `plugin.video.nova` → Settings → Secrets and variables → Actions:

Create this repository variable:
- Name: `UMBRELLA_NL_PUBLIC_REPOSITORY`
- Value: `richardwesterhuis1986-hue/umbrella-nl-repository`

Create this repository secret:
- Name: `UMBRELLA_NL_PUBLIC_REPOSITORY_TOKEN`
- Value: a fine-grained GitHub token restricted to the single destination repository `umbrella-nl-repository`, with Contents: Read and write.

Do not put the token into source files, commits, or chat messages. Do not use a classic personal access token with broad repository access. The workflow safely skips external publishing when the repository variable is empty, and fails clearly if the variable is set but the token is missing.

## First public deployment

1. Save the variable and secret in the private source repository.
2. Trigger the workflow manually, or push a change to `umbrella-nl-development`.
3. Confirm the deployment step succeeds and the public destination receives a `gh-pages` branch.
4. In `umbrella-nl-repository`, open Settings → Pages.
5. Select Deploy from a branch, branch `gh-pages`, folder `/` (root), then Save.

## Verify the public release

Confirm:
- The public repository has `addons.xml`, `addons.xml.md5`, `repository.umbrella.nl-1.0.0.zip`, and the `plugin.video.umbrella/` directory.
- The folder contains both the versioned install ZIP and its matching `*-source.zip`.
- The Pages site serves `addons.xml` and the repository ZIP.
- The source ZIP contains `LICENSE.txt`, `SOURCE-INFO.txt`, add-on XML, Python source and the Dutch language PO file.
- The private repository `plugin.video.nova` remains private.

Only after these checks should the repository add-on be installed in Kodi and the one-time migration from official Umbrella be tested.
