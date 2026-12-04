---
description: Put a DFO chart in your own page that redraws on current data each time a reader opens it, with its source written under it.
template: pattern
status: draft
blocks: [use/studio, build/embed, data/versions]
---

# A live figure in your article

## The problem

You publish an article, a country page or a dashboard that quotes development finance figures. The OECD, the World Bank or the IMF revise their data, and your chart goes out of date the day after it is published. Redrawing it by hand each quarter is slow, and a pasted image carries no source a reader can check.

A live figure solves both. You build the chart once in DFO Studio, share it as a live link, and paste its embed code into your page. Each time a reader opens your page, the chart redraws on the data the DFO holds that day, and the text under it names the source and links to the latest data.

## How it fits together

```mermaid
flowchart LR
  C["Studio card"] --> S["Live share"] --> E["Embed code"] --> P["Your page"]
  P -.->|"each load"| D["Datasets API"]
```

The share stores the question behind the card, its dataset definition, and not the rows. The `spec_id` stays the same when the source is refreshed, so each page load fetches the newest `content_version` for it. [Versions and snapshots](../../data/versions.md) explains the two ids.

## A working example

1. In [Studio](/studio), ask "ODA to health in Nigeria since 2015" and keep the bar chart it draws.
1. Open the card's **⋮** menu, choose **Share**, then the **Embed** tab, and leave **Live Data** selected.
1. Wait while the dialog checks the card and "Adding the source and links…" clears, then select **Copy**.
1. Paste the code into your page's HTML where the chart should appear.

The code is the frame, the lines of text a reader or a search engine sees without the frame, and the script that sizes the frame to its chart. Your copy carries your share's id, the card's title and its source line:

```html title="Embed code for a live card"
<iframe src="https://developmentfinance.org/embed/AbC12345" width="100%" height="640" style="border:0" title="ODA to health in Nigeria"></iframe>
<p>Source: OECD Creditor Reporting System.</p>
<p><a href="https://developmentfinance.org/s/AbC12345">Latest data</a></p>
<script async src="https://developmentfinance.org/embed.js" data-origin="https://developmentfinance.org"></script>
```

Open your page and check that the frame shows the chart, with "Live data · titles and notes written" and a date under it. Keep the `title` attribute: screen readers use it to name the frame.

## When not to use it

- **The numbers must match a printed text.** A live figure changes when the source is revised, so a briefing or report that quotes a value needs a snapshot. Use **Snapshot** in the same dialog and cite it as [Cite the DFO](../../data/cite.md) shows.
- **Your page strips scripts or iframes.** Some content systems remove both. Without the script the frame keeps its pasted height; without the iframe, readers see only the text lines. Link to the share instead.
- **You need the rows in your own chart library.** Pull the dataset with the [Datasets API](/docs/api/get-a-dataset) and draw it yourself.
- **The canvas holds more than 20 data cards.** A live link holds up to 20. Split the canvas, or share a snapshot.

## Reference

- [Analyse in Studio](../../use/studio.md#share-a-result): live links, snapshots, and the messages the Share dialog shows.
- [Embed a chart](../embed.md): the embed code, its height, and troubleshooting.
- [Versions and snapshots](../../data/versions.md): `spec_id` and `content_version`.
- [Cite the DFO](../../data/cite.md): how to cite a figure that must not change.
