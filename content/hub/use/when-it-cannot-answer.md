---
description: How to tell why the DFO could not answer a question, and what to change.
---

# When the DFO cannot answer

When the DFO cannot answer a question, it says why. It does not estimate missing figures.

## No data for the question

The DFO holds no data that answers the question, or none for those places or years. The answer says the data is not available and often suggests other datasets or the nearest series the DFO holds.

What to change:

- Check the years. A source's latest year can be a year or more behind the current one.
- Try a related measure the answer suggests, or name the source you have in mind.
- Check [the sources page](/data/sources) for the datasets the DFO holds, with their years and update schedule.
- If the DFO does not hold the dataset, look for it on the [roadmap](/data/roadmap), where you can vote for datasets under consideration.

## Outside the DFO's scope

The DFO holds data on aid, debt, and related economic, health, and social indicators. If you ask about another topic, such as the weather, share prices, or a news event, the DFO says the question is outside its scope and why. If your question is about development finance and gets this answer, rephrase it with the measure you want, and report the question to data@one.org if it fails again.

## The question has more than one reading

A name such as "Congo" can match more than one place, and a term such as "aid" can match more than one measure. The DFO then lists the readings it found and asks you to choose. Pick one, or ask again with the full place name, such as "Republic of the Congo", or the measure, such as "net ODA disbursements".

When a question looks clear, the DFO picks a reading without asking. Check what it picked under **About this answer** on [/data](/data), or **More Info** on a card in Studio. If it read the question wrongly, ask again with the full name or the exact measure.

## An analysis step was refused

The DFO refuses a calculation when the data cannot support it, or when the request is too large. Common cases:

- Comparing two series that share no year.
- Comparing or adding two series in different units.
- Calculating growth over a period where no series has a value in both the first and the last year (for example, asking for growth to 2024 on a series that ends in 2022). When some series cover both years, any series missing either end year is left out of the result.
- Asking for too much data in one answer, such as every year of aid from every donor to every recipient.

The refusal names the problem and, where it can, a fix, such as a period the data covers. Change the years, ask for both series in one unit (such as US dollars), or narrow the places, and ask again.

## The service was busy or slow

The request fails or takes too long, even when the question is valid. A large dataset can take longer to prepare than one answer allows. The DFO keeps preparing the dataset, and the same request made a few seconds later picks up where preparation left off. The service also limits how many requests it runs at once. In either case, wait a few seconds and ask again. If a request keeps failing, narrow it to fewer places, fewer years, or one measure.

## Report a wrong answer

If the DFO gives a figure you think is wrong, or answers without naming a source, email data@one.org with the question, the time you asked it, and the share link if you have one.

## Refusal codes for developers

Developers and assistants that call the DFO over MCP get a machine-readable code with each refusal. [The MCP server](../reference/mcp.md) lists the codes an assistant meets most often, with the action each one asks of the caller.
