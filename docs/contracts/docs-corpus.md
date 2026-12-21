# Docs corpus contract

The docs corpus is the directory of Markdown and nav files that the build writes and the DFO site serves at `developmentfinance.org/docs`. The site reads it at request time with Fumadocs' runtime Markdown source, [`@fumadocs/local-md`](https://fumadocs.dev/docs/next/integrations/content/local-md), and a version reaches the site by being published to a bucket and named in a pointer file. This page defines contract version 1: the layout, the page and folder files, the block syntax, the roadmap the site's Roadmap page reads, and the published archive.

The website repository holds a corpus that follows this contract, used by its tests, at `src/lib/docs/test/fixtures/corpus/`, and the list of docs URLs the site must keep answering at `src/lib/docs/test/fixtures/urls.json`.

## Layout

A page's path in the corpus is its URL path under `/docs`, with `.md` added. The site serves a page at its URL and its Markdown twin at the URL plus `.md`.

| URL                                      | File                                  |
| ---------------------------------------- | ------------------------------------- |
| `/docs`                                  | `index.md`                            |
| `/docs/start/quickstart`                 | `start/quickstart.md`                 |
| `/docs/tools/oda-reader`                 | `tools/oda-reader/index.md`           |
| `/docs/tools/oda-reader/getting-started` | `tools/oda-reader/getting-started.md` |
| `/docs/skills/oda-measures.zip`          | `skills/oda-measures.zip`             |

A page with pages below it is the `index.md` of its folder. Every other page is a file named after its last URL segment. A corpus never holds both `x.md` and `x/index.md`.

URL paths are fixed. Each path in `baseline-urls.yaml`, the URLs the site must keep answering, keeps its page or file, and a page that moves leaves a redirect behind (see [Redirects](#redirects)).

A folder whose name is in parentheses, such as `tools/(oda)`, is a nav group with no URL. It holds a `meta.json` and nothing else (see [Folders](#folders)).

The corpus holds six kinds of file:

- `.md` files, one per page.
- `meta.json` files, one per folder that holds pages or groups them.
- `corpus.json`, once, at the root.
- `roadmap.json` at the root and one `roadmap/<track>.json` per roadmap track (see [Roadmap](#roadmap)).
- Files the site serves as they are, at their path under `/docs`. The skill zips are the only such files.
- `.svg` files that a `figure` fence names, at their path relative to the page (see [Figures](#figures)). The site inlines them in the page and serves none of them on its own.

The build refuses any `.mdx`, `.js` or `.ts` file, and any `.json` file other than `meta.json`, `corpus.json` and the roadmap files. `@fumadocs/local-md` compiles `.mdx` with `new Function` and imports `meta.js` and `meta.ts` as code, and the corpus gathers pages from repositories under three GitHub owners. The site passes `include: ['**/*.md', '**/meta.json']` to `localMd()`, so `local-md` reads nothing else, and the site reads `corpus.json` and the roadmap files on its own.

## Pages

A page is a `.md` file that opens with YAML front matter. Values are strings, quoted where YAML would read them as another type, such as a timestamp. An essay's `tags`, a pattern's `blocks`, and a page's `keywords` are lists of strings, and the docs home's `home` is a mapping.

| Key             | Required               | Meaning                                                                                                                                                                                                                                                                                                                                                                                                    |
| --------------- | ---------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `id`            | yes                    | The page's id, unique in the corpus and stable when the page moves. It is the id the manifest gives the page, which the site refers to, such as `hub/start/quickstart` or `oda_reader`.                                                                                                                                                                                                                    |
| `title`         | yes                    | The page title, shown as its heading, in the nav, and in the browser tab.                                                                                                                                                                                                                                                                                                                                  |
| `description`   | no                     | One sentence, used as the meta description and in search results.                                                                                                                                                                                                                                                                                                                                          |
| `keywords`      | no                     | Words a reader might search for that the title does not hold, a list of distinct strings. Docs search matches them as it matches the title, and no page shows them.                                                                                                                                                                                                                                        |
| `kind`          | no                     | `page` (the default), `skill` for an agent skill's page, or `external` for a package documented elsewhere.                                                                                                                                                                                                                                                                                                 |
| `external_url`  | with `kind: external`  | Where the package's own documentation lives.                                                                                                                                                                                                                                                                                                                                                               |
| `source_repo`   | no                     | The GitHub repository the page comes from, as `owner/name`.                                                                                                                                                                                                                                                                                                                                                |
| `source_path`   | no                     | The file's path in that repository.                                                                                                                                                                                                                                                                                                                                                                        |
| `source_commit` | no                     | The commit the build read.                                                                                                                                                                                                                                                                                                                                                                                 |
| `last_modified` | no                     | When that file last changed, in UTC ISO 8601 with a trailing `Z`.                                                                                                                                                                                                                                                                                                                                          |
| `template`      | no                     | `essay` for an essay, or `essay-index` for `tech-blog/index.md`, the page that lists the essays (see [Essays](#essays)); `pattern` for a pattern, or `pattern-index` for `build/patterns/index.md`, the page that lists the patterns (see [Patterns](#patterns)); `home` for `index.md`, the docs home (see [Home](#home)); `tab-index` for the landing page of a tab (see [Tab landings](#tab-landings)). |
| `date`          | with `template: essay` | The essay's publication date, as `YYYY-MM-DD`.                                                                                                                                                                                                                                                                                                                                                             |
| `author`        | no                     | The essay's byline. The site shows "The DFO team" without it.                                                                                                                                                                                                                                                                                                                                              |
| `tags`          | no                     | The essay's topics, a list of strings.                                                                                                                                                                                                                                                                                                                                                                     |
| `status`        | no                     | `draft` marks an unfinished essay or pattern, which the site labels as a draft. A draft essay stays out of the RSS feed.                                                                                                                                                                                                                                                                                   |
| `blocks`        | no                     | The pages a pattern combines, as a list of page paths such as `build/embed`.                                                                                                                                                                                                                                                                                                                               |
| `home`          | on `index.md`          | The docs home's heading, jobs and connect panel (see [Home](#home)).                                                                                                                                                                                                                                                                                                                                       |

The build refuses any other key. A skill's own front matter (`name`, `license`) stays in its repository and its zip. The build writes the skill page's header from it.

The body starts below the title and holds no level-1 heading. The site renders `title` as the page heading and puts it at the top of the Markdown twin. Heading anchors are GitHub's slugs of the heading text, so a link written against GitHub keeps working. Fumadocs' custom anchor syntax, `## Heading [#id]`, is not used.

The build removes HTML comments and refuses raw HTML outside code blocks, since the docs share an origin with signed-in sessions. HTML inside a fenced code block is code and stays.

## Links

A link is resolved against the path of the file it is written in.

| Target                   | Written as                                                 | Example from a page in `build/`                                            |
| ------------------------ | ---------------------------------------------------------- | -------------------------------------------------------------------------- |
| Another docs page        | A relative path to its `.md` file, with an optional anchor | `embed.md`, `../data/bundle.md#file-names`, `../tools/oda-reader/index.md` |
| A file in the corpus     | A relative path to the file                                | `../skills/oda-measures.zip`                                               |
| Another page of the site | An absolute path                                           | `/data/sources`, `/studio`                                                 |
| Anything else            | An absolute URL                                            | `https://www.oecd.org/dac/`                                                |

A link to a docs page through an absolute `/docs/...` path is rewritten by the build into the relative form, so the link check covers every link between docs pages. Since files sit at their URL paths, a relative link resolves to the same target in the corpus, in the published archive, and in an offline link check.

A browser resolves a relative link against the page's URL instead, and an index page's URL has no trailing slash. In `/docs/tools/oda-reader`, `getting-started.md` would resolve to `/docs/tools/getting-started.md`. The site therefore rewrites each relative link to the target's absolute `/docs` URL, in the rendered page and in the Markdown twin.

## Block syntax

Pages are CommonMark with the GitHub extensions `@fumadocs/local-md` turns on for `.md` files: tables, task lists, strikethrough, and autolinks. Five more constructs are part of the contract.

### Admonitions

An admonition is a GitHub alert, a block quote whose first line is the kind marker alone.

```md
> [!WARNING]
> Figures before 2010 use an older sector list.
```

The kinds are `NOTE`, `TIP`, `IMPORTANT`, `WARNING` and `CAUTION`. An alert carries no title. The build turns an MkDocs `!!! kind "Title"` block into an alert and its title into a bold first line, as `src/dfo_docs/normalise.py` does.

Fumadocs ships no parser for GitHub alerts, so the site adds a remark plugin that turns each one into its callout component. Alerts are used because they render on GitHub, where source pages are written and reviewed, and read cleanly in the Markdown twin. Fumadocs' Docusaurus-style `:::note` blocks need `remark-directive`, which also reads any `:name` in prose as an inline directive. It turns a time such as `00:00 UTC` in prose into a directive.

### Tabs

A tab set opens with a `:::tabs` line and closes with a `:::` line. A `::tab{label="Label"}` line starts each tab, and the blocks after it, up to the next tab line or the closing line, are its panel. Each of these lines stands alone, with a blank line before and after it.

````md
:::tabs

::tab{label="uv"}

```bash
uv add oda-reader
```

::tab{label="pip"}

Install it into the active environment:

```bash
pip install oda-reader
```

:::
````

A panel may hold any blocks, prose and lists included. A tab set may sit inside a list item, with its lines indented to the item's content. Tab sets do not nest. The build turns MkDocs Material tabs (`=== "Label"`) into this form.

The site finds tab sets by these whole lines after parsing, as its `Markdown.tsx` renderer does, and does not load `remark-directive`, for the reason given under [Admonitions](#admonitions). Fumadocs' own code-block tabs (a `tab="..."` attribute on a fence) and its `npm` fence, which becomes a set of package-manager tabs, are not part of the contract. The site turns both off with `remarkCodeTabOptions: false` and `remarkNpmOptions: false`.

### Code blocks

A code block is a backtick fence with a lower-case language name. The only other text after the language is an optional `title="file name"`, which the site shows above the block. The build renames `py` to `python`. A fence with no language stays plain. A `mermaid` fence holds a diagram, which the site draws.

### Figures

A `figure` fence draws a figure from two SVG files, a wide one for the text column and a narrow one for phones. The site inlines both, so the drawing takes the page's fonts.

````md
```figure
wide: figures/building-blocks.svg
narrow: figures/building-blocks-narrow.svg
alt: Six building blocks inside a frame labelled the DFO.
stepped: true
```

1. We extract the data and translate it into one schema.
2. The data goes into a knowledge graph.
````

Each line is a `key: value` pair. `wide`, `narrow` and `alt` are required, and `stepped` is `true` or `false`. The two paths are relative to the page, and each names an SVG file that the build copies into the corpus at that path from the page's file. The site shows the narrow drawing when the figure itself is under 610 px wide and the wide one otherwise. A stepped figure beside its steps on a wide screen always shows the wide drawing.

With `stepped: true`, the numbered list straight after the fence holds the figure's steps, one per item. The site shows the whole figure and the plain list without JavaScript, and with it shows one step at a time, setting `data-at` on each `svg` element to the step's number, so the file's own style rules choose what each step shows. Each step is one paragraph of text, emphasis, strong, strikethrough and inline code, so it holds nothing a reader could focus or follow. The build and the site refuse a step with a link, a bare URL or email address, an image, a note, HTML, a hard line break or a second block. A paragraph wholly in italics straight after the fence, or after its steps, is the figure's caption.

The build refuses a fence without one of the required keys, a path that leaves the corpus or does not end in `.svg`, a file that is missing, and a file over 1 MiB. An inlined SVG runs in the site's own origin, so the build and the site run the same accept and refuse cases for its content: well-formed XML with one `svg` root, only the SVG drawing elements and presentation attributes on their allowlist, references only to ids in the same file, and style text that loads and runs nothing. The build may also refuse a file that is not well-formed XML where the site's parser is lenient, such as a duplicate attribute, a control character or a stray `<` in an attribute value. The site refuses a version that breaks the same rules and keeps serving the version before it. GitHub shows the fence as a code block.

### Notes

A note is a phrase that shows a short text on hover, focus or tap. The phrase sits in square brackets straight before a footnote reference, and the footnote holds the note.

```md
Tools that work [across publishers][^across] are rare.

[^across]: SDMX shows that it can be done.
```

The site draws the phrase with a dotted underline and shows the footnote's text in a card. A footnote that only notes use leaves the page's footnote list, and a reference with no bracketed phrase before it stays an ordinary footnote. GitHub and the Markdown twin show the phrase in brackets with a numbered footnote.

A reference matches its footnote whatever the case of the label, as in GFM. A note's footnote is one paragraph, since the site shows it inside the sentence. The build and the site refuse a note whose footnote holds more. A footnote that no note uses may hold any blocks.

## Folders

A `meta.json` sets a folder's nav entry in Fumadocs' own [meta format](https://fumadocs.dev/docs/next/page-conventions#meta). The corpus uses two of its keys.

```json
{
  "title": "Build with the DFO",
  "pages": [
    "quickstart",
    "embed",
    "use-a-download-in-code",
    "keys-and-limits",
    "../api"
  ]
}
```

`title` is the folder's name in the nav. A folder with an `index.md` takes that page's title when `title` is absent, and its nav entry links to the page.

`pages` lists the folder's nav entries in display order. Every entry is listed, and the rest syntax (`...`) is not used, so the order is the build's and a page left out of every list is a check failure. An entry takes one of four forms:

| Entry                                                          | Meaning                                                                                                                             |
| -------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------- |
| `embed`                                                        | The page `embed.md`, or the folder `embed/`, in this folder.                                                                        |
| `../api`                                                       | A page or folder one level up. A nav group lists its pages this way, and a folder can take in a sibling, as `build` takes in `api`. |
| `...references`                                                | The entries of the folder `references/`, placed at this level. A skill uses it to list its reference pages directly under itself.   |
| `external:[pydeflate](https://jm-rivera.github.io/pydeflate/)` | A nav link that opens another site.                                                                                                 |

Each page appears in the nav once. When two folders list the same page, Fumadocs places it in the folder that lists it by path, and the build lists each page once. A nav group folder, such as `tools/(oda)`, sits in the folder whose pages it groups, and every entry in its `pages` starts with `../`. A group inside a group is listed the same way, as `../(domains)`.

The root `meta.json` has the title `DFO Docs` and lists the top-level entries, with `index` first.

The other keys of Fumadocs' meta format (`icon`, `defaultOpen`, `collapsible`, `root`, `pagesIndex`, `description`) are not used. The root `meta.json` adds one key of its own, `tabs` (see [Tabs](#tabs)).

## Tabs

The root `meta.json` holds a `tabs` list that splits the corpus into the site's area tabs, in display order.

```json
{
  "title": "DFO Docs",
  "pages": ["index", "start", "build"],
  "tabs": [
    {
      "title": "Get started",
      "icon": "note",
      "paths": ["start", "build/embed"]
    },
    { "title": "Build", "icon": "embed", "paths": ["build"] },
    { "title": "Technical blog", "icon": "edit", "paths": [] }
  ]
}
```

Each tab has a `title`, an `icon` name for the site to resolve, and `paths`: page or folder paths relative to `/docs`, without a leading slash. The build writes the list from `tabs` in the repository's `hub.yaml`.

- A page belongs to the tab whose `paths` entry is its longest prefix, matched on path segments, so `api` matches `api/quickstart` and not `api-v2`. `build/embed` takes that page from a tab that lists `build`.
- The home page (the empty path) belongs to the first tab, and the site links the first tab to the home.
- Every other tab links to the `index.md` of its first `paths` entry when the corpus has one, and otherwise to its first page.
- The same path in two tabs is an error.
- A page other than the home that matches no entry is an error.
- An entry that is neither a page nor a folder holding pages is an error.
- A tab with an empty `paths` list is valid. The site hides it.

Each row needs a non-empty `title`, an `icon`, and `paths` entries that are non-empty and carry no slash at either end. The site refuses a version whose list breaks these rules and keeps serving the version before it.

The `tabs` key is additive, so the contract stays at version 1. The site's meta schema declares `tabs` and drops other unknown keys.

## Tab landings

A tab's landing is the `index.md` of its first `paths` entry. It sets `template: tab-index` and no other template key, and its body is a short intro to the tab. The site draws the body, then the tab's sidebar tree as a list: each group heading, then each page's title as a link with its description. The landing is left out of the list. The tab for the home has no landing file, since its landing is the home.

```yaml
---
id: "hub/data/index"
title: "Data"
description: "Where the numbers come from and how to cite and reuse them."
template: "tab-index"
---
```

The build refuses `tab-index` on any page other than the `index.md` of a tab's first `paths` entry, and refuses any other template key on a `tab-index` page. The key is optional and additive, so the contract stays at version 1.

## Essays

The site's Technical blog is the `tech-blog` folder. Its `index.md` sets `template: essay-index`, and the site draws it as the list of every page that sets `template: essay`, newest `date` first, with the RSS 2.0 feed at `/docs/tech-blog/rss.xml`. An essay is a page like any other, so it has a Markdown twin and a line in `llms.txt`. A draft stays on the list with its label, carries a "Draft:" mark in `llms.txt`, and stays out of the feed. The build writes the essay keys from hub pages only, and drops them from a source repository's pages.

```yaml
---
id: "hub/tech-blog/two-ids-for-every-number"
title: "Two ids for every number"
description: "Why each DFO dataset carries a spec_id for the question and a content_version for the answer."
template: "essay"
date: "2026-12-03"
author: "The DFO team"
tags: ["data model", "provenance"]
status: "draft"
---
```

The build refuses an essay without a `date` that names a calendar day as `YYYY-MM-DD`, a `template` other than `essay`, `essay-index`, `pattern`, `pattern-index`, `home` or `tab-index`, `essay-index` on any page but `tech-blog/index.md`, a `status` other than `draft`, an empty `author`, `tags` that is not a list of distinct non-empty strings, and `author` or `tags` on a page that is not an essay. `date` belongs to an essay, and `status` to an essay or a pattern.

The site checks less. It refuses a version holding an essay without a `YYYY-MM-DD` `date`, a `status` other than `draft`, or an empty `author` or tag, and keeps serving the version before it. It draws a page whose `template` it does not know as a plain page, accepts the other cases the build refuses, and drops a repeated tag.

The essay keys are optional and additive, so the contract stays at version 1.

## Patterns

The Build tab's patterns are the `build/patterns` folder. Its `index.md` sets `template: pattern-index`, and the site draws it as its body followed by the list of every page that sets `template: pattern`, each with its title, description, draft mark and building blocks. A pattern page shows the eyebrow "Pattern", the title, the description, the page actions and a "Building blocks" row that links each page in `blocks` by its title, then the body. The body holds the sections The problem, How it fits together, A working example, When not to use it, and Reference, and a `mermaid` fence in it draws as a diagram. A pattern is a page like any other, so it has a Markdown twin and a line in `llms.txt`, with a "Draft:" mark while it is a draft. The build writes the pattern keys from hub pages only.

```yaml
---
id: "hub/build/patterns/live-figure"
title: "A live figure in your article"
description: "Put a DFO chart in your own page that redraws on current data each time a reader opens it."
template: "pattern"
status: "draft"
blocks: ["start/use-the-website", "build/embed", "data/versions"]
---
```

The build refuses `pattern-index` on any page but `build/patterns/index.md`, `status` or `blocks` on the index, a pattern `status` other than `draft`, `blocks` that is not a list of distinct page paths with no slash at either end, a block that names no page in the corpus, and `blocks` on a page that is not a pattern.

The site checks less. It refuses a version holding a pattern `status` other than `draft`, or `blocks` that is not a list of strings, and keeps serving the version before it. It draws a page whose `template` it does not know as a plain page, and leaves a block that names no page out of the row.

The pattern keys are optional and additive, so the contract stays at version 1.

## Home

The docs home is the hub's root `index.md`. It sets `template: home` and a `home` block that holds the home's text and page lists, and the site draws the home from the block followed by the page body. The heading is the home's `h1`. Each job is a card with its name, title and lede, and links each page in `pages` by its title and description. The connect panel shows its title and text and links its pages. The site keeps the machine entries of the home (the MCP server, `llms.txt`, the Markdown twins, OpenAPI and the Skills), since their addresses are site routes.

```yaml
---
description: What the Development Finance Observatory is and which tool fits your task.
template: home
home:
  heading: What do you want to do?
  jobs:
    - name: Build and embed
      title: Put DFO data in your page or code
      lede: Embed live charts, call the API from the SDKs or over HTTP, or connect an agent.
      pages:
        - build/quickstart
        - build/embed
  connect:
    title: Connect your assistant
    text: Add the DFO to your assistant with one address.
    pages:
      - start/connect-an-assistant
---
```

The build writes `template` and `home` into the site corpus as JSON flow values, which YAML reads back as the same structure. It refuses a root `index.md` without `template: home` and a `home` block, `template: home` or `home` on any other page, and any other template key on the home. In the block it refuses an unknown key at any level; a `heading` that is not a non-empty string; `jobs` that is not a non-empty list of jobs with exactly `name`, `title` and `lede` as non-empty strings and `pages` as a non-empty list; `connect` without `title` and `text` as non-empty strings and `pages` as a list, which may be empty; a `pages` entry that is not a page path with no slash at either end, or that repeats within its list; and a page path that names no page in the corpus.

The site draws a corpus whose home has no `home` block as a plain page. The keys are additive for the site, so the contract stays at version 1.

## External packages

A package that publishes its own documentation has two entries: a page and a nav link. The page, such as `tools/pydeflate.md`, has `kind: external` and `external_url`, and its body is one sentence that links to the package's docs. It keeps `/docs/tools/pydeflate` answering and gives search and the Markdown twin a line. Its folder's `meta.json` lists an `external:[Title](url)` entry with the same URL in place of the page, so the nav opens the package's site.

## Skill zips

A skill offered for install has a zip beside its folder, at `skills/<name>.zip`, served at `/docs/skills/<name>.zip`. The zip holds `<name>/SKILL.md` and `<name>/references/*.md` as committed in the skills repository. The skill's page links to it with `../<name>.zip`.

## Redirects

`corpus.json` lists redirects as page paths without a leading slash, where the empty string is the docs home.

```json
{ "from": "get-started/first-steps", "to": "get-started/get-data" }
```

The site answers `/docs/<from>` with a 308 to `/docs/<to>`, and `/docs/<from>.md` with a 308 to `/docs/<to>.md`. A `to` names a page in the corpus, and a `from` names no page. When a page's path changes, the build adds a redirect from the old path. The build holds back a `redirects.yaml` row whose `from` is still a page, with a warning, and writes it into `corpus.json` in the first build after that page leaves.

## Roadmap

The site's Roadmap page, `/data/roadmap`, reads the roadmap from the corpus version it serves. `roadmap.json` names the tracks in tab order, and each track's categories and entries sit in the document at the `file` its entry gives.

```text
roadmap.json            the tracks, in tab order, each with its file
roadmap/data.json       the Data track's categories and entries
roadmap/platform.json   the Platform track's
```

`src/dfo_docs/schema/roadmap.schema.json` and `src/dfo_docs/schema/roadmap-track.schema.json` define the two documents, and each carries its own `schema_version`. The build writes them from `roadmap/index.yaml` and each `roadmap/<track>.yaml` once the roadmap guards pass, with the `generated_at` and `generator_commit` that `corpus.json` carries. A roadmap guard error stops the build before any source is fetched.

The files travel in the archive and never under `files/`, so the site serves them only through the Roadmap page and its Markdown twin. The site refuses a version whose roadmap breaks the schemas or names a `schema_version` it does not know, and keeps serving the version before it. A version without `roadmap.json`, such as one published before the roadmap joined the corpus, still serves the docs. The Roadmap page then shows the last roadmap the instance loaded, or answers with an error when it has loaded none, and the site logs `roadmap_missing` at ERROR.

## corpus.json

The root `corpus.json` describes the corpus as a whole.

```json
{
  "contract_version": 1,
  "version": "20261203T090000Z-4c73448",
  "generated_at": "2026-12-03T09:00:00Z",
  "generator_commit": "4c7344877f0a5d79721509237cf89308a128e79f",
  "redirects": []
}
```

| Key                | Meaning                                                                                                         |
| ------------------ | --------------------------------------------------------------------------------------------------------------- |
| `contract_version` | The version of this contract the corpus follows.                                                                |
| `version`          | The corpus version, made of the build's UTC start time and the first seven characters of the `dfo-docs` commit. |
| `generated_at`     | The build's UTC start time, in ISO 8601 with a trailing `Z`.                                                    |
| `generator_commit` | The full `dfo-docs` commit.                                                                                     |
| `redirects`        | The redirects, as above.                                                                                        |

## Published versions

Each environment has its own bucket. A published version is immutable, and a pointer names the version the site serves.

```text
versions/<version>/corpus.tar.gz      every .md, meta.json, corpus.json, roadmap file and figure .svg
versions/<version>/files/<path>       every other file, at its path under /docs
versions/<version>/version.json       the archive's SHA-256 and the content digest
current.json                          the pointer
good.json                             the version that passed its smoke test
paused.json                           present while publishing is paused
```

`corpus.tar.gz` is a gzip tar of the corpus with paths relative to its root. The site refuses an archive over 5 MiB, a tar over 20 MiB once unpacked, a file over 1 MiB, or more than 3,000 tar headers, and the publisher refuses such an archive before it writes anything. The site downloads it, and streams the files under `files/` from the bucket on request, so a skill zip never reaches an instance's disk. A version is never overwritten.

`current.json` names the version the site serves:

```json
{
  "contract_version": 1,
  "version": "20261203T090000Z-4c73448",
  "archive": "versions/20261203T090000Z-4c73448/corpus.tar.gz",
  "sha256": "9f2c…",
  "content_sha256": "5b1d…",
  "files": "versions/20261203T090000Z-4c73448/files/",
  "previous": "20261202T060000Z-41627bc",
  "previous_sha256": "e41a…",
  "published_at": "2026-12-03T09:04:12Z"
}
```

| Key                | Meaning                                                            |
| ------------------ | ------------------------------------------------------------------ |
| `contract_version` | The contract version of the corpus in the archive.                 |
| `version`          | The version served.                                                |
| `archive`          | The archive's object path in the bucket.                           |
| `sha256`           | The archive's SHA-256, in lower-case hex.                          |
| `content_sha256`   | The content digest (below). The site ignores it.                   |
| `files`            | The object path prefix of the version's files.                     |
| `previous`         | The version this one replaced, or `null` for the first.            |
| `previous_sha256`  | The SHA-256 of the archive `previous` names, or `null` with it.    |
| `published_at`     | When the pointer was written, in UTC ISO 8601 with a trailing `Z`. |

The publisher uploads the files, then `version.json`, then the archive, then writes `current.json` as one object. A Cloud Storage object write is atomic, so a reader sees the old pointer or the new one. A restore writes `current.json` naming an earlier version.

The content digest is the SHA-256 of what the site serves from a version: every archived file by name and bytes, with `corpus.json` and the roadmap files read without their build fields (`version`, `generated_at`, `generator_commit`), and every file under `files/`. A build whose digest equals the live version's is not published, so builds of unchanged sources at different times leave one version.

`good.json` names a version that passed its smoke test and its archive SHA-256. Pruning keeps that version, and prunes nothing while the bucket has no `good.json`. Only the version the dev bucket's `good.json` marks is promoted. `paused.json` holds the restored version, the reason and the time; while it exists, publishes and promotes to that bucket write nothing unless told to ignore it, and each checks it again just before writing `current.json`. The site reads neither file, nor `version.json`.

Every build of the `dev` branch, whether started by a push, the hourly schedule, or a source repository, publishes to the dev bucket and moves its pointer when its content differs from the live version's, and records the version the dev bucket serves, the version its `good.json` marks, and their archive SHA-256s. A push to `main` builds nothing. Before the production approval it reads the newest of those records and takes the marked version, failing when there is none; after the approval it promotes exactly that version, refusing it if the dev bucket's archive of it has another SHA-256 or its `good.json` marks another version: it copies the version's archive and files unchanged into the production bucket under the same version, then moves the production pointer. Production docs change when `dev` is merged into `main`, and production serves the version the approver saw. A pull request build publishes nothing.

The site refuses a pointer or a `corpus.json` whose `contract_version` it does not know, and keeps serving the version it has. When the archive `version` names fails its checks and the site has nothing loaded, it loads `previous` instead and checks it against `previous_sha256`.

## Changing the contract

Adding an optional front matter key or `corpus.json` key keeps the contract version. So does an optional JSON file that the site reads on its own, as the roadmap files are: the site unpacks every regular file in the archive and reads only the files it knows, so a site that predates the file ignores it. Any other change bumps it: a new required key, a renamed or removed key, a new value for `kind`, a new block construct, or a new file kind that `local-md` reads. A block construct that a site predating it shows as readable Markdown keeps the version. Such a site shows a `figure` fence as a code block, and a note as a bracketed phrase with a numbered footnote. A file kind that no site reads on its own, as the figure SVGs are, keeps it too, since `local-md` reads only pages and `meta.json` files. The site learns to read a new version before the build emits it.

## From the manifest

The build's manifest (`manifest.json`, schema version 2) maps onto the contract field by field.

| Manifest                                                               | Contract                                                                                                                                                                     |
| ---------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `pages[].id`                                                           | front matter `id`                                                                                                                                                            |
| `pages[].path`                                                         | the file's path, `<path>.md`, or `<path>/index.md` for a page with pages below it                                                                                            |
| `pages[].title`, `description`                                         | front matter `title`, `description`                                                                                                                                          |
| `pages[].kind`                                                         | front matter `kind`                                                                                                                                                          |
| `pages[].url`                                                          | front matter `external_url`, and an `external:` entry in the folder's `meta.json`                                                                                            |
| `pages[].source_repo`, `source_path`, `source_commit`, `last_modified` | front matter of the same names                                                                                                                                               |
| `pages[].corpus_path`                                                  | none, since the file's path is its URL path                                                                                                                                  |
| `pages[].bundle_path`                                                  | the zip at `skills/<name>.zip`                                                                                                                                               |
| `nav`                                                                  | the `meta.json` files. A group with a URL segment becomes its folder's `title`, a group without one becomes a `(name)` folder, and `page_id` becomes the folder's `index.md` |
| `redirects`                                                            | `corpus.json` `redirects`                                                                                                                                                    |
