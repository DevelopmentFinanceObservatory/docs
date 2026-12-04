---
description: Put a DFO chart, table, or card on another website, keep it readable to search engines, and choose between live and snapshot data.
---

# Embed a chart

An embed shows a DFO canvas or single card inside another web page, such as an article or report. It is read-only, and readers can hover over charts to read values. Get the embed code from DFO Studio's Share dialog, or create a share in code and put it in an `<iframe>` yourself.

## Copy the code from Studio

1. In Studio, open the Share dialog:
   - For a whole canvas, select **Share** in the Studio header (visible once you are signed in), then open the **Canvas** tab. The code sits under **Embed**.
   - For one card, open the card's share action and select the **Embed** tab.
1. Choose **Live Data** (selected by default) or **Snapshot**. See [Live and snapshot embeds](#live-and-snapshot-embeds) for how they differ. Text cards, and canvases without data cards, always embed as snapshots.
1. Wait for the code to appear, then select **Copy**. For a live embed, Studio first checks that every data card supports live data.
1. Paste the code into your page's HTML where the chart should go.

## The three parts of the embed code

Keep all three parts of the snippet intact. Your copied code follows this layout with your share's id, title, and text.

```html
<iframe src="https://developmentfinance.org/embed/AbC12345" width="100%" height="640" style="border:0" title="German aid to Nigeria"></iframe>
<p>Germany's net ODA disbursements to Nigeria, 1960 to 2024. Current US dollars. OECD DAC2a.</p>
<p><a href="https://developmentfinance.org/s/AbC12345">Latest data</a></p>
<script async src="https://developmentfinance.org/embed.js" data-origin="https://developmentfinance.org"></script>
```

- The `<iframe>` shows the share at `/embed/{id}`, where `{id}` is the share's 8-character id. It spans the width of its container and starts 640 pixels tall. Keep the `title` attribute so screen readers can announce the chart.
- The `<p>` lines state what the cards show and link to the share's page, labelled "Latest data" for a live embed or "Data and sources" for a snapshot. Because the embed page opts out of search indexing, search engines and text readers rely on these lines. Keep them in your HTML.
- The `<script>` resizes the frame to fit its content, between 240 and 1,600 pixels and at least as tall as the `height` attribute. One copy of the script handles every DFO embed on a page.

## When your site removes scripts

Some content management systems strip `<script>` tags from pasted HTML. Without the script, the embed keeps the height set in its `height` attribute. Open the page and adjust `height` until the chart fits.

## Live and snapshot embeds

Use a live embed for pages that should track new data releases. Use a snapshot when your text cites specific numbers that must match the chart.

A live embed redraws each data card with current data on every page load, so readers see the source's latest revision. Titles, notes, and text cards stay as you wrote them. A line under the frame notes that the data is live and shows when the titles and notes were written. If a card fails to refresh, it says so in its place while the other cards show current data.

A snapshot embed freezes the data as it stood when you created it. To update the data, create new embed code and replace the existing snippet.

When you are signed in, you can turn a live share into a snapshot in the Share dialog. The switch is permanent and freezes every embed of that share.

## Make an embed in code

The Python and TypeScript SDKs publish cards as a share, and each share has an embed address. A share is public, so publish only data you would show anyone.

```python
import dfo

data = dfo.search("ODA from Germany to Nigeria, 2015 to 2024").fetch()
chart = dfo.cards.line(data, title="German aid to Nigeria")
share = dfo.share(chart, latest=True)
print(share.embed_url)
```

Put `share.embed_url` in an `<iframe>` with the same attributes as the example above, write your own `<p>` lines under it, and add the `<script>` tag after them. `latest=True` makes a live share and `latest=False` makes a snapshot. In TypeScript, `client.share` returns the embed address in `share.embedUrl`. The cards and shares guides for [Python](https://github.com/DevelopmentFinanceObservatory/sdk/blob/main/python/docs/shares.md) and [TypeScript](https://github.com/DevelopmentFinanceObservatory/sdk/blob/main/typescript/docs/shares.md) cover card types, replacing a live share's cards, and taking a share down.

## Check the embed

Open the frame's `src` address in a browser tab. The canvas or card should appear on its own. Then load your page and check that the frame shows the same canvas or card at a height that fits.

<!-- vale DFO.EditRelative = NO -->

If the frame says "This chart is no longer available", check that `src` contains the full 8-character id from the copied code. If it does, the share was taken down, and you need to create a new share.

<!-- vale DFO.EditRelative = YES -->
