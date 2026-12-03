---
description: What the Development Finance Observatory is and which tool fits your task.
---

# DFO docs

The Development Finance Observatory (DFO) brings development finance data from the OECD, World Bank, IMF, and other publishers into one [knowledge graph](data/ontology.md). All the data uses the same country names, codes, and years, so you can compare or combine figures from different sources without having to clean and standardise them first. For example, you can analyse aid flows from the OECD's Creditor Reporting System (CRS) alongside World Bank figures. DFO Studio, its AI interface, is built by development finance experts.

See the full list of datasets on the [sources page](/data/sources), and check out the [roadmap](/data/roadmap) to see what's in the pipeline.

## Connect your AI assistant

Connect Claude, ChatGPT, Gemini, or Mistral Vibe to the DFO, and your assistant answers development finance questions from DFO data and names the source of each figure. Each assistant needs this server address and no account or token.

```text
https://developmentfinance.org/mcp
```

:::tabs

::tab{label="Claude"}

[Add the DFO to Claude](https://claude.ai/customize/connectors?modal=add-custom-connector&connectorName=DFO&connectorUrl=https%3A%2F%2Fdevelopmentfinance.org%2Fmcp). The link opens Claude with the connector's name and address filled in, and you confirm.

::tab{label="ChatGPT"}

Open [Plugins](https://chatgpt.com/plugins) in ChatGPT, select **+**, then **Add custom MCP server**. Name it DFO, paste the address under **Connection**, choose **No authentication**, and select **Create as a plugin**.

::tab{label="Gemini"}

Open [Connected Apps](https://gemini.google.com/apps) in Gemini on the web, select **Add a custom app**, paste the address, and select **Next**. Custom apps need a personal Google account held by someone in the US aged 18 or over. On Gemini Enterprise, a team administrator can add the server for the team.

::tab{label="Mistral Vibe"}

In [Mistral Vibe](https://chat.mistral.ai), open the **Connectors** page and select **+ Add Connector**. On the **Custom MCP Connector** tab, enter `dfo` as the **Connector name**, paste the address as the **Server URL**, and select **Connect**.

:::

[Connect an assistant](use/connect-an-assistant.md) covers team plans, coding tools such as Claude Code, and a question that checks the connection.

## Where to start

Choose the starting point that matches what you want to do.

| If you want to…                                                    | Use                                                                   | Start here                                                                                                                                |
| ------------------------------------------------------------------ | --------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------- |
| Ask an AI assistant (like Claude or ChatGPT) about the data        | The DFO MCP server, a connector that lets AI assistants use DFO tools | [Connect an assistant](use/connect-an-assistant.md)                                                                                       |
| Make a chart, e.g. French health aid for a briefing                | DFO Studio ([/studio](/studio))                                       | [Analyse in Studio](use/studio.md)                                                                                                        |
| Download data as a CSV, e.g. aid disbursements to Nigeria          | Data search ([/data](/data))                                          | [Find a figure](use/find-a-figure.md)                                                                                                     |
| Pull data into a script or app                                     | The DFO API                                                           | [SDK quickstart](build/quickstart.md)                                                                                                     |
| Load OECD, IMF, or TOSSD data into Python (pandas)                 | DFO Python packages                                                   | Python packages: [ODA reader](../oda_reader/index.md), [IMF reader](../imf-reader/index.md), and [TOSSD reader](../tossd-reader/index.md) |
| Convert amounts between currencies or to constant prices in Python | DFO Python packages                                                   | [pydeflate](/docs/tools/pydeflate)                                                                                                        |
| Manage and load data to a Data Commons Platform instance           | DFO Python packages                                                   | [DCP tools](/docs/tools/dcp-tools)                                                                                                        |

**Do I need an account?**

The DFO, its tools, and its infrastructure are free to use. The MCP server and the API need no account. Calls without a key get 1,000 a day, counted for each visitor holding the site's cookie or for each address without it. Developers whose scripts or pipelines call the API often can sign in and [use an API key](build/keys-and-limits.md), which counts calls against their account at 600 a minute and 10,000 calls a day. Studio gives a guest 5 prompts a day for each network address and then asks you to sign in. A signed-in account gets 75 prompts a day and saves your conversations in Studio.

## Next

- [Connect an assistant](use/connect-an-assistant.md): Add the DFO to Claude, ChatGPT, Gemini, Mistral Vibe, Claude Code, Codex, or Gemini CLI in a few minutes.
- [Find a figure](use/find-a-figure.md): A step-by-step guide to finding a dataset and downloading it as a CSV.
