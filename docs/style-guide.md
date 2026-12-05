# Style guide

These are the house rules for hub pages under `content/hub/` and for the entries in `roadmap/`. [CONTRIBUTING.md](../CONTRIBUTING.md) covers what a page contains: its mode, front matter, examples, callouts, tabs, and links. This guide covers how it reads. Vale checks part of it on every pull request, as [Checking a page with Vale](#checking-a-page-with-vale) describes.

## Describe the current state

A page states what is true of the DFO as it serves readers today. Write each fact in the present tense, as a reader would find it.

- Leave out words that compare with an earlier version: "still" meaning "continues to", and "now" meaning "as opposed to before", as well as "no longer", "previously", "formerly", and "as of". "Now" as a tutorial step, as in "Now run the script", is fine. Vale does not check "still"; look for it by hand.
- Leave out "As of" dates and counts that change as the DFO grows, such as the number of sources or skills. Link the live list instead: `/data/sources`, a Wikibase class page, or the Skills section.
- Put planned work on the roadmap at `/data/roadmap`.
- Where a page needs a fact you cannot check, leave an HTML comment such as `<!-- TODO: link when the API guide is public -->` in place of a guess. The build drops HTML comments from the published corpus.
- Leave out how a page or feature was made: plans, review rounds, people, and dates.

## Lead with the point

Open each page and each section with the answer, the number, or the step. Stop when the point is made. Leave out boilerplate headings such as Overview, Summary, or Conclusion.

## Sentences

Write short sentences. Vale warns at 36 words; split a sentence there unless it is a list of names a reader scans.

Write tutorials and how-tos in the second person: "Open **Share**", "you get a CSV". Reference pages and explanations may use the third person: "The API answers `302`."

Say what a thing is. Cut "not X but Y" and "X, never Y" constructions, and sentences that open with a negation. Keep a real prohibition, such as "Do not commit the key."

Write a negative the plain way: "does not need an account" in place of "needs no account", and "does not create a link" in place of "creates no link". Vale fails a page on a verb followed by "no", such as "needs no", "returns no", or "uses no". "Has no" and "with no" pass, since "the DFO has no project documents" is ordinary English.

Write each paragraph as one line. The mdformat pre-commit hook runs with `--wrap no`.

## Plain words

Use plain verbs (use, build, check, open) and the literal phrase. Use only the adjectives that change the meaning.

Cut marketing adjectives and empty intensifiers. Vale fails a page on any of these words: powerful, robust, actually, seamless, seamlessly, cutting-edge, state-of-the-art, world-class, best-in-class, game-changing, revolutionary, effortless, effortlessly, really, truly, genuinely, and incredibly. The statistical phrases "robust standard error(s)", "robust to", and "powerful test(s)" pass.

Cut hedges and fillers. Vale fails a page on words such as basically, clearly, essentially, just, quite, simply, very, "of course", "note that", "in order to", and "currently". State the fact that would make the hedge true, or leave it out. `Core.Filler` has the full list, chosen from the lists retext-intensify uses; words that state a fact in technical prose, such as may, can, often, usually, and approximately, stay off it. "Statistically significant" and "significantly different" pass.

Leave out "own": "the provider's currency" says the same as "the provider's own currency", and "your agent" the same as "your own agent". Vale fails a page on it.

"Each" is rarely needed. A plural ("the rows"), "a", or "every" usually reads better: "a row is one observation" in place of "each row is one observation". Keep "each" when the sentence means one at a time, as in "check that each part's status is definite". Vale warns on every "each".

Do not use emoji.

## Say what a thing does

A page, file, field, record, API, or pipeline does not think, speak, own, or carry anything. Write what it has, contains, lists, gives, or shows.

- "The refusal's `cause` gives the rule that failed", in place of "the refusal says which rule failed".
- "Every observation has a provenance", in place of "every observation names its provenance".
- "The zip contains the data", in place of "the zip holds the data".
- "Notes can contain links", in place of "notes can carry links".

A language model may read, decide, and ask: Studio, an assistant, or an agent. So may the DFO as an organisation, and the reader.

Vale fails a page on "hold", "held", "carry", and "lives in", and on a thing such as a page, file, field, or API followed by names, says, tells, knows, decides, asks, wants, thinks, understands, believes, suggests, or a verb like them. "Names" fires only before a determiner, so "file names" and "source names" pass.

## Spelling

Write in British English: colour, behaviour, analyse, modelling, labelled, licence (the noun), catalogue, and centre. Use -ise endings, as the hub does: organisation, normalised, summarise.

Vale fails a page on about 1,000 US spellings, each with every inflection: -ize and -yze forms (organize, analyze), -or (color, behavior), -er (center, fiber), -ense (defense), doubled and single l (labeled, fulfill), and others such as catalog, gray, toward, and percent. The match is case-sensitive, so proper nouns such as "World Health Organization" pass. Words that are British in one of their senses stay off the list: meter, license (the verb), program, dialog, practice, check, tire, and story. Check those by hand.

Quoted text keeps its spelling and punctuation. A UI label such as **Customize** in Claude, a message such as "Live data is unavailable right now.", and code such as `color` stay as the product shows them.

## Punctuation

- Do not use em dashes. Use a full stop, a comma, a colon, or brackets. An en dash marks a range, such as 2017–2026.
- Use a colon only before a list or a quotation.
- Use a semicolon only between list items that themselves contain commas.
- Use the Oxford comma: "charts, tables, and headline numbers".

## Headings

Write headings in sentence case: capitalise the first word and proper nouns only. "Analyse in Studio" and "Load it in R" are right; "Load The Data" is wrong. Vale warns on a heading that is not in sentence case, and the `ProseDFO` vocabulary in the Prose package, with `styles/config/vocabularies/Local/accept.txt`, lists the proper nouns it accepts.

## Terms

Use one word for each concept, and the same word on every page. A synonym that is close but not the DFO's term makes a reader wonder whether it means something else.

| Term                                                | Use                                                                                                                    |
| --------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------- |
| the DFO                                             | The Development Finance Observatory, with "the" in running text.                                                       |
| Studio, DFO Studio                                  | The canvas app at /studio.                                                                                             |
| /data                                               | The search page, written as its path.                                                                                  |
| Data Commons                                        | Google's open knowledge graph, two words, both capitalised.                                                            |
| MCP server                                          | The DFO's Model Context Protocol server.                                                                               |
| Datasets API                                        | The API that builds and serves datasets.                                                                               |
| `spec_id`, `content_version`                        | Field names, always in code format.                                                                                    |
| dataset                                             | What a data request returns. One word.                                                                                 |
| indicator                                           | What is measured. Not series, measure, or variable; "statistical variable" only where a page explains the graph model. |
| numbers, data                                       | The values. Not figures; "figure" is a chart or image.                                                                 |
| spec                                                | What a `spec_id` identifies. Not definition or question.                                                               |
| source, provenance                                  | A source is a publisher's data; a provenance is its record in the graph.                                               |
| provider, recipient                                 | The roles in aid. Creditor and debtor for debt. "Donor" only in an OECD name, such as DAC donor code.                  |
| limit                                               | A cap on calls or prompts. Not quota or allowance.                                                                     |
| interpretation                                      | How search reads a question. Not reading.                                                                              |
| fetch                                               | Getting data from the API. Not retrieve.                                                                               |
| CRS, DAC, ODA                                       | Spelled out only where a reader new to them needs it.                                                                  |
| `development-finance`, `@developmentfinance/client` | Package names, in code format.                                                                                         |

## Checking a page with Vale

Vale checks hub pages against the `Core` and `DFO` styles of the Prose package, which `ONEcampaign/ci-tools` releases. `.vale.ini` pins a release by its SHA-256 digest in `Packages`, and `vale sync` installs it into `styles/`. `.vale.ini` applies the styles to `content/hub/**/*.md`, so pages fetched from source repositories stay outside it. It also checks the title and description of each entry in `roadmap/ai-tools.yaml`, `roadmap/data.yaml`, and `roadmap/platform.yaml`, through the view in `styles/config/views/Roadmap.yml`. Vale skips code spans and code blocks, and checks front matter. Vale skips front matter values nested in a mapping, so `scripts/check_home_text.py` runs it on the `home` block of `content/hub/index.md` and names the field of each alert.

| Rule                  | Level   | Checks                                                                                                     |
| --------------------- | ------- | ---------------------------------------------------------------------------------------------------------- |
| `DFO.EmDash`          | error   | Any em dash.                                                                                               |
| `Core.EditRelative`   | error   | "no longer", "previously", "formerly", "anymore", "as of", "is now", "now returns" and similar,            |
| `Core.Marketing`      | error   | The word list under [Plain words](#plain-words).                                                           |
| `Core.Spelling`       | error   | About 1,000 US spellings, with the British form to use. See [Spelling](#spelling).                         |
| `DFO.Terms`           | error   | figures, series, donor, quota, allowance, edition, and StatVar, with the term to use. See [Terms](#terms). |
| `DFO.Holds`           | error   | hold, held, carry, and "lives in". See [Say what a thing does](#say-what-a-thing-does).                    |
| `DFO.Personify`       | error   | A thing followed by a verb of thought or speech. See [Say what a thing does](#say-what-a-thing-does).      |
| `DFO.VerbNo`          | error   | A verb followed by "no", such as "needs no". See [Sentences](#sentences).                                  |
| `DFO.Own`             | error   | "own". See [Plain words](#plain-words).                                                                    |
| `DFO.Each`            | warning | "each". See [Plain words](#plain-words).                                                                   |
| `Core.Filler`         | error   | Hedges and fillers. See [Plain words](#plain-words).                                                       |
| `Core.Headings`       | warning | Headings not in sentence case.                                                                             |
| `Core.SentenceLength` | warning | Sentences over 35 words.                                                                                   |
| `Core.Semicolon`      | warning | A semicolon in a sentence with no comma.                                                                   |
| `Core.Emoji`          | warning | Emoji and pictographs.                                                                                     |

An error fails CI and the pre-commit hook. A warning prints and passes. The package also has suggestions, such as `Core.Negation` and `Core.Still`, which show with `vale --minAlertLevel=suggestion`. Run Vale before you open a pull request:

```bash
vale sync
```

```bash
vale content/hub roadmap/ai-tools.yaml roadmap/data.yaml roadmap/platform.yaml
```

The pre-commit hook runs Vale on the lines each commit adds, with the Vale version CI runs. Claude Code runs the same check on the lines it edits, through the hook in `.claude/settings.json`, and corrects what it finds in the same turn. To accept a new proper noun in headings, add it to `styles/config/vocabularies/Local/accept.txt`, one term per line.

Quoted text, such as a UI message, keeps its wording and spelling, and Vale has no setting that skips a quoted span. Put a comment pair around the quoted lines that fire, turning off only the rule that fires: `<!-- vale DFO.EmDash = NO -->` before them and `<!-- vale DFO.EmDash = YES -->` after. In a table or list, put the pair around the whole table or list. The build drops HTML comments from the published corpus.

The rules, with a passing and a failing sample for each, live in `ONEcampaign/ci-tools`, whose CI checks every rule against its samples. Propose a new rule, or a fix for a false alarm, there. A new release changes the URL and digest in `Packages`.

The Prose workflow (`.github/workflows/prose.yml`) runs the same rules on a pull request and comments on the lines it adds. It also checks the pull request title against Conventional Commits and runs Vale on the body.
