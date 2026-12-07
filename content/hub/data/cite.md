---
description: How to cite a DFO number so a reader can find it again, credit its original publisher, and check its licence.
---

# Cite the DFO

A DFO citation gives the original publisher, then the Development Finance Observatory, where you fetched the data.

A snapshot link lets others fetch the same data you used.

## The two forms

Use the short form in a chart caption or footnote:

```
OECD Creditor Reporting System (CRS) (2026), via the Development Finance Observatory
```

The year is when the DFO prepared the data. The full form, for a reference list, adds the dataset's title, the day you fetched it, the snapshot link, and the date of the snapshot's data:

```
<short form>. "<dataset title>" [dataset]. Retrieved <day you read it> from <snapshot link> (snapshot, data as of <date>).
```

The DFO gives a citation with every result:

- On [/data](/data), open **About this answer** and use **Copy citation** under **Cite as** for the short form.
- In Studio, open a card's **More Info** panel. Switch between **Short** and **Reference list**, then copy the form you need. The card's owner can also create a snapshot link for that card from the same panel, and the full form then cites that link.
- A download bundle includes the citation in `CITATION.cff` (Citation File Format) and `README.md`.

## Via or processed by

A citation reads "via the Development Finance Observatory" when the DFO serves the publisher's numbers unchanged. It reads "processed by the Development Finance Observatory" when the DFO changes them through a currency or constant-price conversion, a sum, a share, a growth rate, a ranking, or another calculation.

## Cite a snapshot

<!-- vale Core.EditRelative = NO -->

A snapshot link keeps the numbers fixed. A live link shows the latest numbers, which can differ from the ones you fetched. On /data or in Studio, open **Share**, select the **Snapshot** tab to create a snapshot link, and cite that link. On /data, a snapshot link opens with "Snapshot · data as of" and the date of its data. [Updates and revisions](updates-and-revisions.md) explains how long the DFO keeps the different kinds of link.

<!-- vale Core.EditRelative = YES -->

## Cite data from the API, an assistant, or the SDK

Cite the version link, `https://developmentfinance.org/data?spec=<spec_id>&v=<content_version>`. It opens the version's page on /data, which shows the exact rows, their sources, and the citation. The `spec_id` identifies the spec (the data request) and the `content_version` identifies the rows, so the link shows the same numbers after the publisher revises the data. The API, the SDKs, and the DFO MCP server all pin the version and return this link:

- The API's pin request, `POST /api/v1/datasets/{spec_id}/{content_version}/pin`, returns it as `pinned.url`. [Call the API directly](../build/api.md) shows the request.
- The Python SDK returns it from `dfo.snapshot_url(member)`, and the TypeScript SDK from `client.snapshotUrl(member)`.
- The DFO MCP server's `export_data` tool returns it as `snapshot_url` when it exports a dataset.

Pinning keeps the version indefinitely. A new pin counts against the caller's daily limit. Pinning a version that is already pinned does not count. A computed result, such as a sum or a ranking from an AI assistant, has no version page. Cite the file link `export_data` returns.

A dataset response also includes a `prepared_at` date and a `citation` block with the short form, the sources, and their licences. In a published piece, give the short form and the version link.

## When to cite the publisher alone

When a citation reads "via", the numbers are the publisher's, so you may cite the publisher directly if you check them against the source. The publisher's citation appears under **Citation** on the source's page on [Sources](/data/sources). When a citation reads "processed by", the numbers are DFO calculations, so cite the DFO.

## Licences

The licence of a source governs its data. The licence appears under **License & Updates** on the source's page on [Sources](/data/sources). The **About this answer** panel on /data, the API's `citation` block, and a download bundle's `README.md` and `SOURCES.md` also give the sources' licences. Read the licence before you republish a chart or table. OECD data, for example, is licensed under the OECD's terms and conditions, while the World Bank's International Debt Statistics have a Creative Commons Attribution licence.
