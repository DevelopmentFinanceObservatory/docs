---
description: How to cite a DFO figure so a reader can find the same number, credit its original publisher, and check its licence.
---

# Cite the DFO

A DFO citation credits the original publisher, then names the Development Finance Observatory, through which you reached the data. Cite a snapshot link so the reader finds the number you used.

## The two forms

Use the short form in a chart caption or footnote:

```
OECD Creditor Reporting System (CRS) (2026), via the Development Finance Observatory
```

The year is when the DFO prepared the data. The full form, for a reference list, adds the dataset's title, the day you retrieved it, the snapshot link, and the day the snapshot captured its data:

```
<short form>. "<dataset title>" [dataset]. Retrieved <day you read it> from <snapshot link> (snapshot, data as of <date>).
```

You rarely type either. The DFO provides a citation with each result:

- On [/data](/data), open **About this answer** and use **Copy citation** under **Cite as** for the short form.
- In Studio, open a card's **More Info** panel. Switch between **Short** and **Reference list**, then copy the form you need. The card's owner can also create a snapshot link for that card from the same panel, and the full form then cites that link.
- A download bundle includes the citation in `CITATION.cff` (Citation File Format) and `README.md`.

## Via or processed by

A citation reads "via the Development Finance Observatory" when the DFO passes the publisher's figures through unchanged. It reads "processed by the Development Finance Observatory" when the DFO changes them through a currency or constant-price conversion, a sum, a share, a growth rate, a ranking, or another calculation. The DFO chooses the wording from the steps that produced the figure, so a copied citation is already right.

## Cite a snapshot

<!-- vale DFO.EditRelative = NO -->

A snapshot link keeps the numbers it captured. A live link shows the latest figures, which can differ from the ones you published. On /data or in Studio, open **Share**, select the **Snapshot** tab to create a snapshot link, and cite that link. On /data, a snapshot link opens with "Snapshot · data as of" and the day it captured its data. [Updates and revisions](updates-and-revisions.md) explains how long the DFO keeps each kind of link.

<!-- vale DFO.EditRelative = YES -->

## Cite data from the API, an assistant, or the SDK

Cite the version link, `https://developmentfinance.org/data?spec=<spec_id>&v=<content_version>`. It opens the version's page on /data, which shows the exact rows, their sources, and the citation. The `spec_id` names the question and the `content_version` names the rows, so the link shows the same figures after the publisher revises the data. The API, the SDKs, and an assistant each pin the version and return this link:

- The API's pin request, `POST /api/v1/datasets/{spec_id}/{content_version}/pin`, returns it as `pinned.url`. [Call the HTTP API directly](../build/http-api.md) shows the request.
- The Python SDK returns it from `dfo.snapshot_url(member)`, and the TypeScript SDK from `client.snapshotUrl(member)`.
- An assistant connected to the DFO returns it as `snapshot_url` when it exports a dataset with `export_data`.

Pinning keeps the version indefinitely. A new pin counts against the caller's daily allowance, and pinning a version that is already pinned costs nothing. A computed result, such as a sum or a ranking from an assistant, has no version page. Cite the file link `export_data` returns.

A dataset response also includes a `prepared_at` date and a `citation` block with the short form, each source, and each source's licence. In a published piece, give the short form and the version link.

## When to cite the publisher alone

When a citation reads "via", the figures are the publisher's, so you may cite the publisher directly if you check the figure against its source. The publisher's citation appears under **Citation** on the source's page on [Sources](/data/sources). When a citation reads "processed by", the figure is a DFO calculation, so cite the DFO.

## Licences

Each source's licence governs its data. The licence appears under **License & Updates** on the source's page on [Sources](/data/sources). The **About this answer** panel on /data, the API's `citation` block, and a download bundle's `README.md` and `SOURCES.md` also name each source's licence. Read the licence before you republish a chart or table. OECD data, for example, is under the OECD's own terms and conditions, while the World Bank's International Debt Statistics carry a Creative Commons Attribution licence.
