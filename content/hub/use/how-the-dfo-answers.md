---
description: How the DFO turns a question into a figure, which steps use a language model and which run as code, and when it asks, plans, or refuses.
---

# How the DFO answers a question

Every figure the DFO returns comes from a published dataset, with its source named. Language models read your question and choose the dataset. Code fetches the data and runs every calculation, so the figures in a table or chart come from the data itself. Because models can misread a question or pick the wrong dataset, check any figure against its named source before you publish it.

## From a question to a figure

Take the question "How did France's net ODA change between 2015 and 2023?"

1. A model reads the question and breaks it into parts: what is measured (net ODA), the place (France), the years (2015 to 2023), and any unit or source you named.
1. The DFO searches its knowledge graph for matching measures. The graph holds data from the OECD, the World Bank, the IMF, and other publishers under shared codes for places, years, and units.
1. A model picks the best match, and the DFO checks that the match has data for the places and years you asked about.
1. The result is a dataset definition. Its ID, the `spec_id`, is computed from the definition itself, so the same definition always gets the same ID.
1. Code fetches the data for that definition, with the source of every row. Each fetch gets a `content_version`, which changes when the publisher revises the data. An answer that quotes both `spec_id` and `content_version` points to the exact data it used.
1. The change between two years is a calculation, so code runs it as a named analysis step over the fetched data. In Studio, a card's **More Info** lists these steps.

The figures and their sources then reach you through [/data](/data), [DFO Studio](/studio), a connected assistant (such as Claude or ChatGPT), or the API.

## What the models do

Google's Gemini models read your question and, in Studio, plan the analysis and write the reply. Jev, a model from TypeSafe, matches your question to the DFO's datasets. Fetching data, converting units, arithmetic, and building charts all run as code.

The DFO answers only from the datasets in its knowledge graph. It does not draw on the open web or on a model's memory of figures.

A written reply is another matter. In Studio, a model writes the reply around the cards, and a connected assistant writes its own answer from the data the DFO sent. A model can misstate or round a figure as it writes, so check the reply against the table, the chart, or the named source.

## When the DFO asks, plans, or refuses

- It asks when your question has more than one reading. "Congo" fits two countries, and "aid" fits several measures. The DFO shows the readings it found and lets you choose.
- It plans before a large piece of work in Studio. For a broad question, Studio drafts a step-by-step research plan and waits for you to approve it under **Start building?**.
- It refuses when it holds no data for the question or when the question falls outside development finance. It says which, and it may suggest the nearest series it holds. [When the DFO cannot answer](when-it-cannot-answer.md) covers what to do next.

A connected assistant gets the same readings and refusals as data, and decides itself what to do with them. It may choose a reading for you, or answer from its own knowledge after a refusal, so check that its answer names a DFO source.

## One engine behind every route

/data, Studio, connected assistants, and the API all run the same search over the same data. They differ in what they do with the result:

- /data answers one question with a table you can download and share.
- Studio adds analysis steps, charts, tables, and a written reply on a canvas.
- A connected assistant receives the data and its source, then writes its own answer.
- The API returns the dataset definition and the data to your code.

## Who runs the DFO

The DFO is an initiative by ONE Data, part of the ONE Campaign, with support from The Rockefeller Foundation, through its public charity RF Catalytic Capital, and Google.org. It is built on Data Commons, Google's open knowledge graph. [About the DFO](/about) has more, and the [AI policy](/ai-policy) explains what happens to the text you type. Report a wrong or unsourced answer to data@one.org.
