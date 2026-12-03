---
description: A DFO skill is a folder of development finance methodology that an AI agent loads when a question calls for it.
---

# What a skill is

A skill is a folder of methodology in plain Markdown files that an AI agent loads when a question calls for it. The DFO's skills hold what an experienced development finance analyst knows: which measure answers a question, what a dataset covers, and where its totals count the same money twice.

## How an agent uses a skill

At the start of a session, an agent reads each installed skill's one-paragraph description. It loads the rest of a skill only when a question matches that description. Asked "Should I use grant equivalents or gross disbursements to compare Japan's and France's ODA effort?", Claude Code with the DFO skills installed loaded `oda-measures` and two of its reference files:

```text
Skill  oda-measures
Read   .claude/skills/oda-measures/references/flow-types.md
Read   .claude/skills/oda-measures/references/grants-loans-psi.md
```

It answered that grant equivalents are the fairer measure for two donors that lend heavily, and that grant-equivalent figures start in 2018, so the comparison should start there too, the year the OECD made grant equivalents its headline ODA measure. Claude Code did not open the skill's third reference file, on current and constant prices.

Some skills point to others. `oda-dataset-selection` sets out which ODA dataset answers which question and names the skill to load next, such as `oda-dac1` for a donor's total ODA.

## The format

The DFO's skills follow the [Agent Skills](https://agentskills.io/specification) format, so any agent that supports it can load them. A skill is one folder named after the skill:

```text
oda-measures/
├── SKILL.md
└── references/
    ├── flow-types.md
    ├── grants-loans-psi.md
    └── price-basis.md
```

`SKILL.md` opens with front matter. `name` matches the folder, `description` is the text an agent checks against a question, and `license` is `CC-BY-4.0` for every DFO skill. In a skill with a `references/` folder, the body of `SKILL.md` says what the skill covers, lists the reference files, and says when to read each one. `references/` holds the longer material, such as definitions, method notes, and defaults. A short skill, such as `oda-dataset-selection`, holds its whole method in `SKILL.md`.

## The DFO's skills

The DFO publishes 14 skills. Seven explain one dataset each, such as `oda-crs` for the OECD Creditor Reporting System and `debt-ids` for the World Bank's International Debt Statistics. The other seven explain a subject across datasets, split between development assistance (such as `oda-measures`) and sovereign debt (such as `debt-sustainability`). Each skill has its own page in these docs, with its files and a zip to download. For aid questions, start with [`oda-dataset-selection`](../../dfo-skills/oda-dataset-selection/SKILL.md).

DFO Studio and the DFO's MCP server use the same skills. A DFO search result names the skills that fit the datasets returned, and the agent loads them with `get_skill`. You do not need to install the skills in DFO Studio or in an agent connected to the MCP server. Install them when you work in an agent that does not call the DFO, or when you want the method at hand in every session. [Use skills in your own agent](skills-in-your-agent.md) shows how to install them in Claude, ChatGPT, Gemini, Codex, or another agent.
