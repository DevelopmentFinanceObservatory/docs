---
description: Turn a question into cards in DFO Studio, check how each card was made, download the rows, and share a Studio canvas or a /data search result as a live link or a snapshot.
---

# Analyse in Studio

DFO Studio turns a question into cards on a canvas (charts, tables, headline figures, and text). Use it when a question needs more than one figure, such as a comparison, a ranking, a share, or a trend across several places. For a single figure, [/data](/data) is quicker ([Find a figure](find-a-figure.md)).

## Before you start

You can use Studio without an account. A guest gets 5 prompts a day for each network address, so people on one office network share that allowance. Studio asks you to sign in once it runs out. A signed-in account gets 75 prompts a day and saves your conversations under **My History**. Both allowances reset at midnight UTC.

A prompt is any message you send, including a follow-up, and any change to a card's unit, years, or places.

## Ask a question

Go to [/studio](/studio) and type a question, or pick one under **Try one of these**. Name the places, years, and measure if you know them. For example, ask "Compare health aid to Kenya and Uganda since 2015".

What happens next depends on your question:

- If it has more than one reading, such as a place name that matches two countries, Studio asks which one you mean. Choose one to continue.
- If it is broad, Studio proposes a research plan showing the data it will fetch and the steps it will run. Read the plan. Reply with any changes you want, or choose **Approve** under **Start building?** to run the plan.
- If it is narrow, Studio fetches the data and builds the cards straight away.

Studio then adds the cards to the canvas and writes a short reply that names the source of each figure. A model writes that reply, so check its numbers against the cards.

## Check how a card was made

Open **More Info** on a data card.

- **How this card was made** shows the steps from the fetched data to the result, with the formula under **Calculated as** where the result is calculated.
- **Keep in mind** lists the assumptions and warnings to read before you use the figure.
- **Cite as** gives the citation in a short form and a reference-list form, each with a copy button.

## Change a card

Ask for a change in a follow-up message, such as "show it in constant prices" or "add Tanzania". You can also change a card's unit, years, or places from the card itself, or show a chart as a table, which uses no prompt.

Add your own words as a note on a card, or as a text card with a title and body text.

## Share a result

You can share a Studio canvas, a single card, or a [/data](/data) search result as a live link or a snapshot. A live link reruns the query each time someone opens it, so readers see the latest figures. Use one for something a team checks regularly, such as a monthly dashboard. A snapshot stores the rows captured when you create the link, so the numbers stay fixed. Use one when the figures need to match a briefing, report, or other static document.

> [!WARNING] Cite a snapshot link in a report, in the form [Cite the DFO](../data/cite.md) provides. A reader who opens a live link next year sees the latest figures, which may differ from your report.

### Share from Studio

Open **Share** on the canvas header. The dialog has three tabs:

- **Chat + Canvas** shares the conversation and every card in it.
- **Canvas** shares only the cards.
- **Data** downloads the rows behind the cards, one file per card, as CSV, Excel, or Parquet, with each card's sources and citation. This tab creates no link.

To share a single card, open **Share** from its **⋮** menu for the **Link** and **Embed** tabs ([Embed a chart](../build/embed.md) shows how to put a canvas or card on another site).

To make a link:

1. On the **Canvas** tab, or on a card's **Link** or **Embed** tab, choose **Live Data** (selected by default) or **Snapshot**.
1. For a live link, wait while the dialog shows "Checking cards…" and counts the cards it has checked. The link appears once the dialog has tried every data card. A card the dialog could not check does not hold the link back.
1. Select the copy button next to the link.

A live link holds up to 20 data cards. **Chat + Canvas** is always a snapshot, because the conversation quotes the cards' numbers. A canvas with no data card and a single text card are always snapshots too, as nothing on them changes. A snapshot captures the canvas or card when you create it, and the **Canvas** tab says "Read-only, frozen at this moment." Make a new link to share updated charts. Studio links made before live links existed are snapshots.

Studio links are unlisted. Anyone with the link can open it without signing in, and the page tells search engines not to index it. You can share as a guest, though a guest link stays as made. You cannot turn it into a snapshot or remove it later, so sign in before you share if you might want to.

### What a Studio live link shows

When someone opens a live link, Studio redraws each data card on current data. Titles, notes, and text cards stay as you wrote them, and the page shows when they were written, for example "Live data · titles and notes written 3 Oct 2026".

A card whose period follows the newest data moves with each new release. When some series have no value for that period, the card names them, for example "3 series have no 2024 value: Chad, Mali, Niger". Select that line to see every series left out under "Left out" in **More Info**. A card with fixed years keeps them.

If one card cannot be refreshed, the other cards still show current data and that card shows one of these messages:

- "Current data is temporarily unavailable. Try again later." Select **Try again** on the card, or open the link again later.

<!-- vale DFO.EditRelative = NO -->

- "This card can no longer be refreshed."

<!-- vale DFO.EditRelative = YES -->

- "Live data is unavailable for this link."

**Download Data** on a live card gives the current rows. When the rows are still being prepared, it says "Current data is still being prepared. Try again in N seconds."

An embed follows its link mode. A live embed redraws its cards when the page loads, and a snapshot embed shows the numbers it was made with.

### Turn a live link into a snapshot

When you are signed in, select **Make this link a snapshot** under a live link you made to stop updates. The dialog says: "To stop live updates, make this link a snapshot. Everyone who has the link then sees the numbers it shows now, and they stay that way. This cannot be undone." The link keeps its address and drops the "Live data" line. Make a new link to share live data again.

### Share a search result

Anyone can share a /data search result without signing in.

1. Run a search on [/data](/data), such as "CRS disbursements to Nigeria for health" ([Find a figure](find-a-figure.md)).
1. Select **Share**. For a single dataset, the share panel opens next to the table. For several datasets, it opens as a dialog.
1. Choose **Live Data** (selected by default) or **Snapshot**.
1. Once the link replaces "Creating link…", select the copy button.

Opening the link loads [/data](/data) with the original query sentence and results table, rerunning your stored question for a live link or returning the captured rows for a snapshot. [Updates and revisions](../data/updates-and-revisions.md) shows how the Datasets API identifies live queries and snapshots.

### Check the link

Open the link in a private or incognito window:

- A Studio link opens the canvas or card in read-only mode, and a live canvas shows a "Live data" line.
- A /data search link opens /data with the same query sentence and table.
- A snapshot link shows the same values as when you created it.

### When a link fails

When a snapshot cannot be created, most error messages suggest sharing a live link.

<!-- vale DFO.EmDash = NO -->

| Message                                                                                                      | Cause                                                                 | Fix                                                                                                         |
| ------------------------------------------------------------------------------------------------------------ | --------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------- |
| "This result is too large to capture as a snapshot…"                                                         | The Datasets API caps the size of each response.                      | Narrow the search (fewer countries, a shorter time range, or a more specific measure) or share a live link. |
| "This result describes a family of series rather than specific ones…"                                        | The query matches a group of series with no specific data to capture. | Choose a more specific measure in the query sentence, or share a live link.                                 |
| "The data platform can't capture this result right now." / "The data platform couldn't capture this result." | The data platform could not create the snapshot.                      | Share a live link, or download the data and send the file.                                                  |
| "Couldn't create the link — try again."                                                                      | Link creation failed.                                                 | Try again.                                                                                                  |

<!-- vale DFO.EmDash = YES -->

Studio declines a live link while checking the cards if a card cannot be refreshed, the canvas has more than 20 data cards, or live data is unavailable. Select **Share a snapshot instead** to make a snapshot of the same canvas or card. The dialog says why:

- `"{title}" cannot show live data, so this canvas has no live link.` The dialog names each card that cannot be refreshed. For one card, it reads "This card cannot show live data, so it has no live link."
- "A live link holds up to 20 data cards and this canvas has {count}."
- "Live data is unavailable right now."

Here {title} is the card title and {count} is the number of data cards.

If the dialog could not check a card, it still creates the live link and shows "1 card could not be checked just now. It tries again when the link opens."

## Next

- [Cite the DFO](../data/cite.md): how to cite a snapshot link.
- [Updates and revisions](../data/updates-and-revisions.md): the IDs behind live and snapshot links, for fetching exact rows in code.
- [Embed a chart](../build/embed.md): put a Studio canvas or card on your own website.
