# Style guide

These are the house rules for hub pages under `content/hub/`. [CONTRIBUTING.md](../CONTRIBUTING.md) covers what a page holds: its mode, front matter, examples, callouts, tabs, and links. This guide covers how it reads. Vale checks part of it on every pull request, as [Checking a page with Vale](#checking-a-page-with-vale) describes.

## Describe the current state

A page states what is true of the DFO as it serves readers today. Write each fact in the present tense, as a reader would find it.

- Leave out words that compare with an earlier version: "still" meaning "continues to", and "now" meaning "as opposed to before", as well as "no longer", "previously", "formerly", and "as of". "Now" as a tutorial step, as in "Now run the script", is fine. Vale does not check "still"; look for it by hand. A changelog entry describes a change, so it may use these words.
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

Write each paragraph as one line. The mdformat pre-commit hook runs with `--wrap no`.

## Plain words

Use plain verbs (use, build, check, open) and the literal phrase. Use only the adjectives that change the meaning.

Cut marketing adjectives and empty intensifiers. Vale fails a page on any of these words: powerful, robust, actually, seamless, seamlessly, cutting-edge, state-of-the-art, world-class, best-in-class, game-changing, revolutionary, effortless, effortlessly, really, truly, genuinely, and incredibly. The statistical phrases "robust standard error(s)", "robust to", and "powerful test(s)" pass.

Pages carry no emoji.

## Spelling

Write in British English: colour, behaviour, analyse, modelling, labelled, licence (the noun), catalogue, and centre. Use -ise endings, as the hub does: organisation, normalised, summarise.

Vale fails a page on a fixed list of US spellings that are errors in British English, such as "color", "analyze", and "labeled". Forms in -ize are outside the check, since British usage accepts them, so follow the -ise rule by hand.

Quoted text keeps its own spelling and punctuation. A UI label such as **Customize** in Claude, a message such as "Live data is unavailable right now.", and code such as `color` stay as the product shows them.

## Punctuation

- Use no em dashes. Use a full stop, a comma, a colon, or brackets. An en dash marks a range, such as 2017–2026.
- Use a colon only before a list or a quotation.
- Use a semicolon only between list items that themselves contain commas.
- Use the Oxford comma: "charts, tables, and headline figures".

## Headings

Write headings in sentence case: capitalise the first word and proper nouns only. "Analyse in Studio" and "Load it in R" are right; "Load The Data" is wrong. Vale warns on a heading that is not in sentence case, and the vocabulary in `styles/config/vocabularies/DFO/accept.txt` lists the proper nouns it accepts.

## Terms

Spell product and data terms the same way on every page.

| Term                                                | Use                                                              |
| --------------------------------------------------- | ---------------------------------------------------------------- |
| the DFO                                             | The Development Finance Observatory, with "the" in running text. |
| Studio, DFO Studio                                  | The canvas app at /studio.                                       |
| /data                                               | The search page, written as its path.                            |
| Data Commons                                        | Google's open knowledge graph, two words, both capitalised.      |
| MCP server                                          | The DFO's Model Context Protocol server.                         |
| Datasets API                                        | The API that builds and serves datasets.                         |
| `spec_id`, `content_version`                        | Field names, always in code format.                              |
| dataset                                             | One word.                                                        |
| CRS, DAC, ODA                                       | Spelled out only where a reader new to them needs it.            |
| `development-finance`, `@developmentfinance/client` | Package names, in code format.                                   |

## Checking a page with Vale

Vale checks hub pages against the `DFO` style in `styles/DFO/`; `.vale.ini` names the version CI runs. `.vale.ini` applies the style to `content/hub/**/*.md`, so pages fetched from source repositories stay outside it. Vale skips code spans and code blocks.

| Rule                 | Level   | Checks                                                                                                                 |
| -------------------- | ------- | ---------------------------------------------------------------------------------------------------------------------- |
| `DFO.EmDash`         | error   | Any em dash.                                                                                                           |
| `DFO.EditRelative`   | error   | "no longer", "previously", "formerly", "anymore", "as of", "is now", "now returns" and similar, outside the changelog. |
| `DFO.Marketing`      | error   | The word list under [Plain words](#plain-words).                                                                       |
| `DFO.Spelling`       | error   | A fixed list of US spellings, with the British form to use.                                                            |
| `DFO.Headings`       | warning | Headings not in sentence case.                                                                                         |
| `DFO.SentenceLength` | warning | Sentences over 35 words.                                                                                               |

An error fails CI and the pre-commit hook. A warning prints and passes. Run Vale before you open a pull request:

```bash
vale content/hub
```

The pre-commit hook runs Vale on each hub page you commit. To accept a new proper noun in headings, add it to `accept.txt`, one term per line.

Quoted text, such as a UI message, keeps its own wording and spelling, and Vale has no setting that skips a quoted span. Put a comment pair around the quoted lines that fire, turning off only the rule that fires: `<!-- vale DFO.EmDash = NO -->` before them and `<!-- vale DFO.EmDash = YES -->` after. In a table or list, put the pair around the whole table or list. The build drops HTML comments from the published corpus.

Each rule has a folder `tests/fixtures/vale/<Rule>/` with `pass.md`, `fail.md`, and `expected.txt`. `fail.md` holds one line per token or pattern of the rule, and `expected.txt` lists the strings Vale should match there. CI runs `python3 scripts/check_vale_fixtures.py`, which fails when the matches differ from `expected.txt` (so a token removed from a rule fails), when `pass.md` raises an alert from its rule, or when a rule lacks a file. Add all three files with a new rule, and add a line to `pass.md` for each false alarm you fix.
