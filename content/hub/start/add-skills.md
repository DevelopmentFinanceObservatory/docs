---
description: Install the DFO skills in Claude, ChatGPT, Gemini, Claude Code, Codex, or another agent that reads Agent Skills.
---

# Add DFO skills to your assistant

Claude Code and Codex install every DFO skill at once, as the `dfo` plugin. Claude, ChatGPT, Gemini, and other agents load one skill at a time, from the zip on the skill's page. The steps below install [`oda-measures`](../../dfo-skills/oda-measures/SKILL.md), the skill on how ODA is measured, so you can test your setup with the question at the end. For another skill, repeat the steps with the zip from its page.

A DFO search result lists the skills that fit its data. An assistant connected to the [DFO MCP server](connect-an-assistant.md) can read those skills with `get_methodology` while it answers that question. Reading a skill this way installs nothing. Install the skills when you want the method in every session, including sessions that do not call the DFO.

:::tabs

::tab{label="Claude Code"}

Run these commands in a Claude Code session:

```text title="Claude Code"
/plugin marketplace add DevelopmentFinanceObservatory/skills
/plugin install dfo@dfo
```

Start a new session. The plugin installs every DFO skill and connects the [DFO MCP server](connect-an-assistant.md).

::tab{label="Codex"}

Run these commands in a terminal:

```bash
codex plugin marketplace add DevelopmentFinanceObservatory/skills
codex plugin add dfo@dfo
```

Start a new Codex session. The plugin installs every DFO skill and connects the [DFO MCP server](connect-an-assistant.md).

::tab{label="Claude"}

Uploaded skills need code execution. In Claude, open **Settings**, then **Capabilities**, and turn on **Code execution and file creation** if it is off.

1. Open the [`oda-measures`](../../dfo-skills/oda-measures/SKILL.md) page and choose **Download this skill as a zip**.
1. In Claude, open **Customize**, then **Skills**.
1. Click **+**, then **Create skill**, then **Upload a skill**.
1. Upload `oda-measures.zip`.

::tab{label="ChatGPT"}

ChatGPT supports skills on Business, Enterprise, Healthcare, and Edu plans, depending on workspace settings.

1. Open the [`oda-measures`](../../dfo-skills/oda-measures/SKILL.md) page and choose **Download this skill as a zip**.
1. In ChatGPT, open **Plugins**, then the **Skills** tab.
1. Click **Add**, then **Upload from your computer**, and select `oda-measures.zip`.

::tab{label="Gemini"}

Gemini supports skills for signed-in users aged 18 or over. These steps are for gemini.google.com, and the Gemini app on a Mac works the same way.

1. Open the [`oda-measures`](../../dfo-skills/oda-measures/SKILL.md) page, choose **Download this skill as a zip**, and unzip it.
1. On gemini.google.com, click **Customize** in the sidebar, then **Skills** at the top.
1. Click **Create**, then **Upload**.
1. Select the `oda-measures` folder and click **Open**.
1. Review the skill, then click **Create**.

::tab{label="Another agent"}

An agent that reads the Agent Skills format loads a skill from a folder.

1. Open the [`oda-measures`](../../dfo-skills/oda-measures/SKILL.md) page and choose **Download this skill as a zip**.
1. Unzip `oda-measures.zip` into the folder your agent reads skills from. The zip contains one folder, `oda-measures`, with `SKILL.md` and `references/` inside.
1. Start a new session.

Keep the `oda-measures` folder intact, because `SKILL.md` refers to the files in `references/` by relative path.

:::

## Check that it works

Ask: "Should I use grant equivalents or gross disbursements to compare Japan's and France's ODA effort?" An agent that has loaded `oda-measures` recommends grant equivalents and says the comparison should start in 2018, when grant-equivalent data begins.

[What a skill is](skills.md) explains how an agent picks a skill.

## Keep the skills current

The DFO revises its skills as methods and sources change. A plugin install updates from the skills repository. Run `/plugin marketplace update dfo` in Claude Code, or `codex plugin marketplace upgrade` for Codex.

A zip is a copy of the skill from the day you downloaded it. To update a zip install, download the zip again, delete the old skill, and install the new one.
