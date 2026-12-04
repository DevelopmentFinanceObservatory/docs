---
description: How to tell why the DFO could not answer a question, and what to change.
---

# When the DFO cannot answer

When the DFO cannot answer a question, it gives the reason. It does not estimate missing numbers.

## No data for the question

The DFO has no data that answers the question, or none for those places or years. The answer states that the data is not available and often lists the nearest indicators the DFO has.

What to change:

- Check the years. A source's latest year can be a year or more behind the current one.
- Try a related indicator the answer lists, or name the source you have in mind.
- Check [the sources page](/data/sources) for a source's years and update schedule.
- If the DFO lacks the source, look for it on the [roadmap](/data/roadmap), where you can vote for sources under consideration.

## Outside the DFO's scope

The DFO covers aid, debt, and related economic, health, and social indicators. If you ask about another topic, such as the weather, share prices, or a news event, the DFO returns an out-of-scope answer with the reason. If your question is about development finance and gets this answer, rephrase it with the indicator you want, and report the question to data@one.org if it fails again.

## The question has more than one interpretation

A name such as "Congo" can match more than one place, and a term such as "aid" can match more than one indicator. The DFO then lists the interpretations it found. Pick one, or ask again with the full place name, such as "Republic of the Congo", or the indicator, such as "net ODA disbursements".

When the search finds one likely interpretation, the DFO uses it without asking. Check which one it used under **About this answer** on [/data](/data), or **More Info** on a card in Studio. If it read the question wrongly, ask again with the full name or the exact indicator.

## An analysis step was refused

The DFO refuses a calculation when the data cannot support it, or when the request is too large. Common cases:

- Comparing two indicators that have no year in common.
- Comparing or adding two indicators in different units.
- Calculating growth over a period where no indicator has a number in both the first and the last year for the same place, or for the same provider and recipient pair. An example is growth to 2024 when the data ends in 2022. When some places or pairs have numbers for both years, the result leaves out any place or pair missing either end year.
- Asking for too much data in one answer, such as every year of aid from every provider to every recipient.

The refusal gives the problem and, where one exists, a fix, such as a period the data covers. Change the years, ask for both indicators in one unit (such as US dollars), or narrow the places, and ask again.

## The DFO was busy or slow

The request fails or takes too long, even when the question is valid. A large dataset can take longer to prepare than one answer allows. The DFO keeps preparing it, and the same request made a few seconds later returns it once it is ready. The DFO also limits how many requests it runs at once. In either case, wait a few seconds and ask again. If a request keeps failing, narrow it to fewer places, fewer years, or one indicator.

## Report a wrong answer

If the DFO gives a number you think is wrong, or answers without giving a source, email data@one.org. Include the question, the time you asked it, and the share link if you have one.

## Refusal codes for developers

Developers and assistants that call the DFO over MCP get a refusal with a machine-readable code. [The MCP server](../reference/mcp.md) lists the codes an assistant gets most often, with the caller's next action for every code.
