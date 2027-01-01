---
description: A DFO skill is a folder of development finance methodology that an AI agent loads when a question calls for it.
---

# What a skill is

A skill is a folder of methodology in plain Markdown files that an AI agent loads when a question calls for it. The DFO's skills set out what an experienced development finance analyst knows: which measure answers a question, what a source covers, and where its totals count the same money twice.

## How an agent uses a skill

At the start of a session, an agent reads the one-paragraph descriptions of the installed skills. It loads the rest of a skill only when a question matches that description. Asked "Should I use grant equivalents or gross disbursements to compare Japan's and France's ODA effort?", Claude Code with the DFO skills installed loaded `oda-measures` and two of its reference files:

```text
Skill  oda-measures
Read   .claude/skills/oda-measures/references/flow-types.md
Read   .claude/skills/oda-measures/references/grants-loans-psi.md
```

It answered that grant equivalents are the fairer measure for two providers that lend heavily. It added that the comparison should start in 2018, when grant-equivalent data begins and the OECD made grant equivalents its headline ODA measure. Claude Code did not open the skill's third reference file, on current and constant prices.

Some skills give another skill to load next. `oda-dataset-selection` sets out which ODA source covers which question and gives the skill to load next, such as `oda-dac1` for a provider's total ODA.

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

`SKILL.md` opens with front matter. `name` matches the folder, `description` is the text an agent checks against a question, and `license` is `CC-BY-4.0` for every DFO skill. In a skill with a `references/` folder, the body of `SKILL.md` states what the skill covers, lists the reference files, and gives the condition for reading every file. `references/` contains the longer material, such as definitions, method notes, and defaults. A short skill, such as `oda-dataset-selection`, has its whole method in `SKILL.md`.

## The DFO's skills

The DFO publishes 14 skills. Seven explain a single source, such as `oda-crs` for the OECD Creditor Reporting System and `debt-ids` for the World Bank's International Debt Statistics. The other seven explain a subject across sources, split between development assistance (such as `oda-measures`) and sovereign debt (such as `debt-sustainability`). Every skill has a page in these docs, with its files and a zip to download. For aid questions, start with [`oda-dataset-selection`](../../dfo-skills/oda-dataset-selection/SKILL.md).

DFO Studio and the DFO MCP server draw on the same skills. A DFO search result lists the skills that fit the datasets returned. Studio reads them when it answers, and an assistant connected to the MCP server can read them with `get_methodology`. Reading a skill this way installs nothing. Install the skills when you work in an agent that does not call the DFO, or when you want the method in every session. [Add DFO skills to your assistant](add-skills.md) shows how to install them in Claude, ChatGPT, Gemini, Codex, or another agent.
