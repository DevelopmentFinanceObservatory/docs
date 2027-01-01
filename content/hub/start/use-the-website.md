---
title: Use the website
description: What /data and DFO Studio return, plus limits, downloads, citations, and link behaviour.
---

# Use the website

The DFO website has two tools, and both work without an account. [/data](/data) returns one dataset for a question, with its sources, version, and citation. [Studio](/studio) produces a canvas of charts, tables, headline numbers, and text from one or more datasets for comparisons, rankings, shares, or trends across places. A model generates the short text beside Studio cards, so check its numbers against the cards.

## Studio limits

A guest gets 5 Studio prompts a day per IP address, so people on one office network share the limit. A signed-in account gets 75 prompts a day and keeps conversation history. Both limits reset at midnight UTC. Any message sent counts as a prompt, including a follow-up.

## Downloads

A /data download is a zip of the data as CSV with source, citation, and metadata files, or the data file alone as CSV, Excel, or Parquet. **Choose CSV columns** makes a CSV without the labels and codes you do not need. [The data bundle](../data/bundle.md) describes every file.

A Studio data download exports the rows behind the cards as one file per card in CSV, Excel, or Parquet, with the cards' sources and citation.

## Citations

Citations read "via the Development Finance Observatory" for unchanged publisher numbers, and "processed by" for converted or calculated results. [Cite the DFO](../data/cite.md) gives the short form, the reference-list form, and source licences.

## Share a result

A /data search, a Studio canvas, or a single card can be shared as a live link or a snapshot:

- A live link runs the query again whenever opened, showing the latest data. Use one for a page checked regularly.
- A snapshot stores the rows captured when the link was made, keeping the numbers fixed. Use one when the numbers must match a report or briefing, and cite it.

[Versions and snapshots](../data/versions.md) explains the `spec_id` behind a live link and the `content_version` behind a snapshot.

Shared links are unlisted, include a `noindex` tag to keep them out of search results, and open without an account. Anyone can share a /data or Studio result without signing in, though a guest Studio link cannot be turned into a snapshot or removed later.

### Studio links

Sharing a conversation with its canvas always creates a snapshot, because the conversation quotes the cards' numbers. A canvas with no data cards, or a single text card, is always a snapshot too. A live Studio link can include up to 20 data cards.

When a live Studio link opens, data cards redraw on current data and data downloads from a live card return current rows. Titles, notes, and text cards stay as written, along with the date they were written. Cards set to the latest period update on new releases, leaving out places with no value for that period; cards with fixed years keep them. If one card cannot refresh, the other cards still update and that card shows a message in its place.

Signed-in users can turn a live link they made into a snapshot. The link keeps its URL and shows the numbers of that moment from then on. The change cannot be undone, so make a new link to share live data again.

### Embeds

An embedded canvas or card follows its link mode, redrawing on load when live and staying fixed when a snapshot. [Embed a chart](../build/embed.md) covers the embed code and keeping embeds readable to search engines.

### When a link fails

A snapshot fails in three cases:

- The result is larger than the Datasets API returns in one response. Narrow the search to fewer places, fewer years, or a more specific indicator, or share a live link.
- The query matches a family of indicators with no specific rows to capture. Choose a more specific indicator, or share a live link.
- The Datasets API cannot create the snapshot. Share a live link, or download and send the file.

A live Studio link fails when a card cannot refresh, when the canvas has more than 20 data cards, or when live data is unavailable; make a snapshot instead. If a card cannot be checked when the link is made, the link is still created and that card is checked again when opened.
