---
description: Find a figure on /data, check how the DFO read your question, and download the data with its citation or share a link.
---

# Find a figure

This walkthrough finds Kenya's population from 2000 onwards on [/data](/data) and downloads it with its source and citation. It takes a few minutes and needs no account. The years on the site may differ from those below as the source adds new data.

## Ask

Go to [/data](/data), type **Population of Kenya** in the search box, and press Enter.

After a few seconds, the page restates your question as a sentence, such as:

> Kenya's total population, 1960 to 2025.

The sentence is your search. Click a part of it, such as the years, to change that part.

## Change the years

1. Click **1960 to 2025** in the sentence to open the **Edit Time Range** panel.
1. Change the first year to 2000.
1. Click **Apply**.

The sentence updates to "Kenya's total population, 2000 to 2025".

## Check what the DFO read

Before you use the figure, open **About this answer** under the sentence. Each row shows one thing the DFO read from your question, such as the measure, the place, the years, or the unit, with a control to change it. A row the DFO filled in itself, such as a unit you omitted, says why. Below the rows, the panel lists up to three further sections:

- **Keep in mind** lists any other assumptions behind the answer and notes how the series differ. It appears only when there is something to note.
- **Inside this total** appears for totals and lists the series they add up.
- **Source** names the publisher, the dataset, and its licence, with a citation you can copy using **Copy citation**.

Further down the page, **Results Preview** lists the rows, newest year first. Click **Load more** to see the rest.

## Download

Click **Download CSV (zip)**. The zip holds the data as a CSV file, with `README.md`, `SOURCES.md`, `CITATION.cff`, and `datapackage.json` beside it. In the CSV, each place, measure, and source appears as a code (such as `country/KEN`) beside a column with its name. A `provenance` column names the source of each row.

The arrow beside the button opens **Download options**, where you can choose Excel or Parquet, or download the data file alone. [The data bundle](../data/bundle.md) describes every file.

## Share a link

Click **Share** and choose the kind of link:

- **Live Data** runs the search again each time someone opens the link, so it shows the latest data.
- **Snapshot** keeps showing these exact rows.

Copy the link. The panel also includes a **Download link**, which downloads the data as a zip with its citation.

## Cite the figure

Use **Copy citation** under **Source** in **About this answer**. The citation names the source and the year you read it, then the DFO, such as "World Development Indicators (2026), via the Development Finance Observatory". When the DFO has converted the figures, for example into another currency, the citation replaces "via" with "processed by". Add a snapshot link when the cited figure must stay fixed. [Cite and licence](../about/cite-and-licence.md) gives the short and full citation forms and the licence of each source.

## When /data sends you to Studio

A question that needs analysis, such as a ranking or a comparison of several measures, gets the message "This looks like a question for Studio." Studio fetches several datasets, runs calculations, and charts the results. [Analyse in Studio](studio.md) shows how.
