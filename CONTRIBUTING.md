# Contributing to the DFO docs

Issues and pull requests are welcome. The ONE Data team maintains this repository. Open an issue to discuss a large change, such as a new section or a new source repository, before you write it. Contributors follow the [Code of Conduct](https://github.com/DevelopmentFinanceObservatory/.github/blob/main/CODE_OF_CONDUCT.md). Report security issues through the "Report a vulnerability" button under the repository's Security tab, as the [security policy](https://github.com/DevelopmentFinanceObservatory/.github/blob/main/SECURITY.md) describes.

The DFO docs serve analysts who know the DAC and the CRS, write some Python or R, and need data they can trust in their own work. AI assistants read the same pages.

## Where pages live

The site publishes hub pages from Markdown files under `content/hub/` in this repository. Source pages live in each source repository's docs folder, and the build fetches them through a row in `sources.yaml`.

```text
dfo-docs/
├── content/hub/          hub pages; a page's URL is its path here
│   ├── index.md          Home, published at /docs
│   ├── build/            how-tos for taking data and charts into your own work
│   ├── data/             where the data comes from, how it is modelled, and how to cite it
│   ├── reference/        reference pages, such as the MCP server's tools
│   └── use/              using the DFO: Studio, /data, assistants, and skills
├── hub.yaml              the nav: hub pages, grouping headings, and source mounts
└── sources.yaml          the registry of source repositories
```

A hub page publishes at its path under `content/hub/` without the `.md` suffix, so `content/hub/data/cite.md` publishes at `/docs/data/cite`. Its place in the nav comes from `hub.yaml`, so a page can move in the nav without changing its URL. Only pages named in `hub.yaml` publish.

A source repository with several pages groups them by mode in `tutorials/`, `how-to/` and `about/`, as `tossd-reader` does.

## Writing a page

Each page does one job. Pick its mode before writing:

- A tutorial teaches by doing, from a fresh start to one working result.
- A how-to solves one task for a reader who already knows the basics.
- A reference page lists facts to look up: fields, codes, endpoints.
- An explanation says why things are the way they are.

Split a page that mixes modes. A tutorial that needs to explain the data model should link to the explanation page.

Write to the [style guide](docs/style-guide.md); Vale checks part of it on each pull request.

Every page starts with front matter carrying a one-sentence `description`. The site uses it as the page's meta description.

```markdown
---
description: Search for CRS disbursements on /data and download them as a CSV.
---

# Get data
```

Use DFO values in examples, including `country/NGA`, CRS purpose 12220, finance type 110, and a real `spec_…` id. Show the output first, whether a table, response or screen, then the call or steps that produce it. Each example must run when pasted into a fresh shell or session. Put its imports and setup on the page or in one linked setup section. Run every example before publishing it and paste the output the command produced, trimmed with a visible `…`. Source repositories test their own examples.

End every page with a `## Next` section of one or two links, each with a sentence saying what the reader gets there. Leave out boilerplate headings such as Overview, Summary or Conclusion.

Use only three callouts, `!!! note`, `!!! tip` and `!!! warning`. Leave them untitled and indent the body four spaces. The build renders them as site alerts. A title becomes a bold line of its own straight after the alert marker, so put the point in the body. Use callouts for optional material and keep required information in the page body.

```markdown
!!! warning
Studio links are always snapshots.
```

The build passes collapsible `???` blocks through unchanged, where they render as raw text. Leave them out.

Show a right and a wrong example as two consecutive fences titled `Right` and `Wrong`, such as ```` ```python title="Right" ````. Keep both visible. An explanation of either half goes in the fence as an ordinary comment.

Use tabs only for alternatives a reader picks one of, such as curl or Python, pandas or R, or one assistant or another. Each tab contains a working example that gives the same result as the others. Leave a blank line after `:::tabs`, before and after each `::tab` line, and before the closing `:::`. The formatter mangles tabs without these blank lines.

````markdown
:::tabs

::tab{label="curl"}

```bash
curl -s "$DFO_API/..."
```

::tab{label="Python"}

```python title="quickstart.py"
...
```

:::
````

Title a fence that contains a file the reader saves, such as ```` ```json title=".mcp.json" ````. Draw a diagram as a `mermaid` fence, such as `flowchart LR`, with short node labels in plain words.

## Writing an essay

An essay for the Technical blog is a hub page in `content/hub/tech-blog/`, listed under the Technical blog heading in `hub.yaml`. Its front matter adds `template: essay` and a `date` as `YYYY-MM-DD`, and may set `author` (the site shows "The DFO team" without it), `tags`, and `status: draft` while it is unfinished. The build fails an essay without a date.

```markdown
---
description: Why each DFO dataset carries a spec_id for the question and a content_version for the answer.
template: essay
date: "2026-12-03"
author: The DFO team
tags: [data model, provenance]
---

# Two ids for every number
```

The site lists essays newest first at `/docs/tech-blog`, with a draft labelled as one. A draft stays out of the RSS feed and carries a "Draft:" mark in `llms.txt`.

An essay can draw SVG figures and show notes on hover. Keep a figure's two SVG files in a `figures/` folder beside the essay and name them in a `figure` fence, and write a note as a bracketed phrase before a footnote reference, `[across publishers][^across]`. The docs corpus contract (`docs/contracts/docs-corpus.md`, "Figures" and "Notes") gives the rules the build checks.

## Writing a pattern

A pattern for the Build with the DFO tab is a hub page in `content/hub/build/patterns/`, listed under the Patterns heading in `hub.yaml`. Its front matter adds `template: pattern`, `blocks` (the paths of the pages it combines, which the build checks), and `status: draft` while it is unfinished. The body holds the sections The problem, How it fits together (a `mermaid` diagram), A working example, When not to use it, and Reference.

```markdown
---
description: Put a DFO chart in your own page that redraws on current data each time a reader opens it.
template: pattern
status: draft
blocks: [use/studio, build/embed, data/versions]
---

# A live figure in your article
```

The site lists patterns at `/docs/build/patterns` and shows each block by its page title.

## Links

- Between corpus pages, use relative `.md` links, such as `../data/versions.md`. The site turns them into `/docs/…` URLs, and CI checks that each target exists.
- Hub pages link into a source's pages through the corpus layout, `corpus/<source name>/…`. From `content/hub/index.md`, the ODA reader's landing page is `../oda_reader/index.md`.
- For site pages outside the docs, use root-relative links such as `/data`, `/data/sources` or `/studio`. CI skips these, so check each one against the site.
- For anything else, use an absolute `https://` URL.

Only published pages are valid link targets. The link check fails for a page absent from `hub.yaml` or in a disabled source.

## Publishing a source repository's docs

A source repository keeps its pages in a docs folder and declares them in a nav sidecar. The build looks for the sidecar at `docs/mkdocs.yml`, then a root `mkdocs.yml`, then a root `zensical.toml`. The docs root is the sidecar's own `docs_dir`, resolved from the folder the sidecar sits in.

Use a root `mkdocs.yml` when user-facing pages sit in a subfolder separate from a repository's internal docs. `apis` publishes `docs/guide/` this way:

```yaml
site_name: API
docs_dir: docs/guide
extra:
  dfo:
    path: api
nav:
  - Quickstart: quickstart.md
  - Conventions: conventions.md
  - Resolve a question: resolve-a-question.md
  - Get a dataset: get-a-dataset.md
  - Look things up: look-things-up.md
```

`site_name` is the section title. `extra.dfo.path` is the public path, so these pages publish under `/docs/api`. The nav lists every page to publish. Only pages reached by a nav entry enter the corpus. The build warns about any other page in the docs root.

Then register the repository in `sources.yaml`:

```yaml
- name: dfo-apis
  repo: DevelopmentFinanceObservatory/apis
  ref: dev
  docs_dir: docs/guide
  path: api
  title: API
```

In `sources.yaml`, `docs_dir` sets which folder the build checks out. Match it to the sidecar's `docs_dir`. Set `path` to `extra.dfo.path`. The build fails if they differ. Add a `mount` entry in `hub.yaml` that names the source row. To register a repository before publication, set `enabled: false` with a `reason` and leave it out of `hub.yaml`. A mount for a disabled source fails the build. Every registered repository must be public. [docs/development.md](docs/development.md) covers `exclude`, `kind: external`, `kind: skill`, and each build failure.

Before opening a pull request in the source repository, check its nav against its pages from a `docs` checkout. Then check links from the source repository's docs folder:

```bash
uv run python scripts/check_nav.py /path/to/source-repo
lychee --offline /path/to/source-repo/docs/guide/
```

## Rebuilding on a source merge

The build workflow runs when a source repository sends a `repository_dispatch` event of type `source-docs-updated` to this repository, with the client payload `{"source": "<owner/repo>", "sha": "<commit>"}`. The run log names both. A run on `dev` publishes the staging corpus; production promotes that version after approval. Runs queue per branch, so a burst of merges ends with one run that includes the last of them.

A source repository in the DevelopmentFinanceObservatory organisation sends the event by calling the reusable workflow. Add this file as `.github/workflows/notify-docs.yml`:

```yaml
name: Notify dfo-docs
on:
  push:
    branches: [main] # the repository's default branch

jobs:
  notify:
    uses: DevelopmentFinanceObservatory/docs/.github/workflows/notify-docs.yml@dev
    secrets: inherit
```

The workflow reads the organisation variable `DOCS_DISPATCH_APP_CLIENT_ID` and the organisation secret `DOCS_DISPATCH_APP_PRIVATE_KEY`, which belong to a GitHub App with contents write on this repository only. It fails with a message naming whichever is missing.

An hourly scheduled run rebuilds from the registry's branches, which covers repositories that send no event. It writes nothing when the corpus is unchanged.

## Checking a source pull request

A source repository can build the hub with a pull request's docs before it merges. Call the reusable workflow `check-source-docs.yml` on `pull_request`. Add this file as `.github/workflows/check-docs.yml`:

```yaml
name: Check dfo-docs
on:
  pull_request:
    branches: [main] # the branch the repository's row in sources.yaml tracks as `ref`

permissions:
  contents: read

jobs:
  check:
    uses: DevelopmentFinanceObservatory/docs/.github/workflows/check-source-docs.yml@dev
```

The workflow builds the corpus with the pull request's merge commit in place of the repository's row, then checks links. It fails when merging would turn hub `dev` red. Any public repository can call it, in any organisation. It takes no inputs and no secrets, so the caller sets neither `with:` nor `secrets:`.

A pull request that removes or renames a page fails until the hub has redirects for it. Fix it in this order:

1. Open a pull request here that adds the `redirects.yaml` rows the failure names, and for a renamed excluded page the new `exclude` pattern.
1. Merge it. The build holds back a redirect whose source is still a page, so `dev` stays green until the source change lands.
1. Re-run the check on the source pull request and merge it.
1. Drop any `exclude` pattern the build warns matches nothing. Dropping it before the source merge would publish the page it holds back.

The check can be a required status check on the source repository. The caller's organisation must allow this reusable workflow, `actions/checkout`, `astral-sh/setup-uv` and `taiki-e/install-action` in its allowed-actions policy.

## Checking a change here

```bash
uv run ruff check .
uv run ruff format --check .
uv run ty check src/dfo_docs
vale sync
uv run pytest
vale content/hub
uv run python scripts/build.py --out /tmp/dfo-docs-build
lychee --config lychee.toml /tmp/dfo-docs-build/corpus/
```

The build clones every enabled source over HTTPS without credentials, so none of this needs ONE's cloud access. Run `uv run pre-commit install` once, and pre-commit then runs the formatters, the hygiene checks and the prose check on each commit. The prose check fails on a Vale error in a line the commit adds. Claude Code runs the same check after each edit it makes, through the hook in `.claude/settings.json`, which needs [uv](https://docs.astral.sh/uv/).

## Pull requests

Branch from `dev` and open the pull request into `dev`. A push to `dev` rebuilds the corpus the site reads, and a pull request runs the build without publishing. A draft pull request runs the same CI as a ready one, and the Prose workflow comments on the prose it adds. CI runs ruff, ty, the tests on Python 3.13 and 3.14, Vale on the hub pages, actionlint and zizmor on the workflows, the build, and the link check, and the `ci` check passes only when all of them pass. The `corpus` branch and the staging publish wait for every check. A page change needs a description in its front matter and working links. Code changes need tests and must pass these checks.

Commit messages follow Conventional Commits, such as `docs(hub): describe the first run without a cache`.

Maintainer internals are in [docs/development.md](docs/development.md).
