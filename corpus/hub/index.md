---
description: What the Development Finance Observatory is and which tool fits your task.
template: home
home:
  heading: Get started with the DFO
  jobs:
    - name: Website and sources
      title: Find, check, and cite data
      lede: Search the data and download it with its sources.
      pages:
        - start/use-the-website
        - data/where-the-numbers-come-from
        - data/known-limitations
        - data/cite
    - name: Assistants and skills
      title: Ask questions in plain language
      lede: Use Studio or an AI assistant to query the data, make charts, and share them.
      pages:
        - start/connect-an-assistant
        - start/add-skills
        - data/how-the-dfo-answers
        - data/when-it-cannot-answer
    - name: API and embeds
      title: Put DFO data in your page or code
      lede: Embed live charts, call the API from the SDKs or over HTTP, or connect an agent.
      pages:
        - start/quickstart
        - build/embed
        - build/api
        - build/build-an-agent
  connect:
    title: Connect your AI assistant
    text: Add the DFO to your assistant with one address. You can use the MCP server without an account or token.
    pages:
      - start/connect-an-assistant
      - build/build-an-agent
---

# Development Finance Observatory

The Development Finance Observatory (DFO) combines development finance data from the OECD, the World Bank, and other publishers in one [knowledge graph](data/ontology.md). It also includes development indicators from [Data Commons by Google](https://datacommons.org) and the [UN System Data Commons](https://data.un.org).

You can compare or combine data from different sources without cleaning and standardising it first. For example, you can analyse aid flows from the OECD's Creditor Reporting System (CRS) alongside World Bank debt data.

Development finance experts build the DFO. See the [sources page](/data/sources) for every source and the [roadmap](/data/roadmap) for sources planned next.

## Connect your AI assistant

Connect any AI assistant, including Claude, ChatGPT, Gemini, or Mistral Vibe, using only this server URL. The assistant can then answer development finance questions from DFO data and read the DFO skills.

```text
https://developmentfinance.org/mcp
```

:::tabs

::tab{label="Claude"}

Select [Add the DFO to Claude](https://claude.ai/customize/connectors?modal=add-custom-connector&connectorName=DFO&connectorUrl=https%3A%2F%2Fdevelopmentfinance.org%2Fmcp). The link opens Claude with the connector name and URL already filled in, and you confirm.

::tab{label="ChatGPT"}

Open [Plugins](https://chatgpt.com/plugins) in ChatGPT, select **+**, then **Add custom MCP server**. Name it DFO, paste the URL under **Connection**, choose **No authentication**, and select **Create as a plugin**.

::tab{label="Gemini"}

Open [Connected Apps](https://gemini.google.com/apps) in Gemini on the web, select **Add a custom app**, paste the URL, and select **Next**. On Gemini Enterprise, a team administrator can add the server for the team.

::tab{label="Mistral Vibe"}

In [Mistral Vibe](https://chat.mistral.ai), open the **Connectors** page and select **+ Add Connector**. On the **Custom MCP Connector** tab, enter `dfo` as the **Connector name**, paste the URL as the **Server URL**, and select **Connect**.

:::

See [Connect an assistant](start/connect-an-assistant.md) for team plans and coding tools, including Claude Code, Codex, and Gemini CLI.

## Where to start

| Task                                                                      | Use                                                                   | Start here                                                                                                               |
| ------------------------------------------------------------------------- | --------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------ |
| Ask an AI assistant such as Claude or ChatGPT about the data              | DFO MCP server, for searching and fetching DFO data from an assistant | [Connect an assistant](start/connect-an-assistant.md)                                                                    |
| Make and share a chart for a briefing, or download and cite data as a CSV | DFO Studio ([/studio](/studio)) or data search ([/data](/data))       | [Use the website](start/use-the-website.md)                                                                              |
| Pull data into a script or app                                            | DFO API                                                               | [SDK quickstart](start/quickstart.md)                                                                                    |
| Read OECD, IMF, or TOSSD data in Python                                   | DFO Python packages                                                   | [ODA reader](../oda_reader/index.md), [IMF reader](../imf-reader/index.md), and [TOSSD reader](../tossd-reader/index.md) |
| Convert amounts between currencies or to constant prices in Python        | DFO Python packages                                                   | [pydeflate](/docs/tools/pydeflate)                                                                                       |
| Manage and load data to a Data Commons Platform instance                  | DFO Python packages                                                   | [DCP tools](/docs/tools/dcp-tools)                                                                                       |

## Accounts and limits

The DFO, its tools, and its infrastructure are free to use. You can use the MCP server and the API without an account.

API calls without a key are limited to 1,000 a day. Developers whose scripts make more calls can sign in and [use a free API key](build/keys-and-limits.md) for 10,000 calls a day.

In Studio, guests have 5 prompts a day, and users with a free account have 75 prompts a day.
