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
- A download bundle includes the citation in `CITATION.cff` (Citation File Format) and `README.md`. A dataset's Excel file has a `sources` sheet.

## Via or processed by

A citation reads "via the Development Finance Observatory" when the DFO serves the publisher's numbers unchanged. It reads "processed by the Development Finance Observatory" when the DFO changes them through a currency or constant-price conversion, a sum, a share, a growth rate, a ranking, or another calculation.

## Use the publisher's attribution text

Some publishers ask to be cited in set words, and some licences require it. The DFO keeps that text for every source that states one. When you republish the data, use it beside the DFO citation. You find it in these places:

- The README, `SOURCES.md`, and `CITATION.cff` of a download bundle.
- The `sources` sheet of a dataset's Excel file. An Excel file of a Studio card has the data alone, so download the card's bundle.
- The page that a version's `cite_as` link opens.
- The `attribution` field of the entries in `citation`, in the version details that the API returns.

## Cite a snapshot

<!-- vale Core.EditRelative = NO -->

A snapshot link keeps the numbers fixed. A live link shows the latest numbers, which can differ from the ones you fetched. On /data or in Studio, open **Share**, select the **Snapshot** tab to create a snapshot link, and cite that link. On /data, a snapshot link opens with "Snapshot · data as of" and the date of its data. [Updates and revisions](updates-and-revisions.md) explains how long the DFO keeps the different kinds of link.

<!-- vale Core.EditRelative = YES -->

## Cite data from the API, an assistant, or the SDK

Use the `cite_as` URL from the version you used. It has the form `https://developmentfinance.org/v/{cv}`. A dataset can change as new observations arrive. This link identifies the version behind your numbers. `cite_text` gives the short form of the citation, to use with that link.

Before you publish the link, check the version's `retention`. A `temporary` version is removed after the date and time in `expires_at`, such as `2027-01-26T09:30:00Z` (an example, given in UTC). The link then shows how to rebuild the version in a browser, and returns HTTP 410 with `version_expired` to other clients. After 12 months in which nobody uses a dataset that has no permanent or saved version, the DFO deletes it, and the link then returns 404. A signed-in user can [make the version permanent](updates-and-revisions.md#make-a-version-permanent) with an API key before that date.

[Call the API directly](../build/api.md) shows how to save the version details. In a downloaded [bundle](bundle.md), copy the citation from `CITATION.cff` and check `SOURCES.md` for the licences and the publishers' attribution texts. Keep a copy of the data alongside your analysis.

## When to cite the publisher alone

When a citation reads "via", the numbers are the publisher's, so you may cite the publisher directly if you check them against the source. The publisher's citation appears under **Citation** on the source's page on [Sources](/data/sources). When a citation reads "processed by", the numbers are DFO calculations, so cite the DFO.

## Licences

The licence of a source governs its data. The licence appears under **License & Updates** on the source's page on [Sources](/data/sources). The **About this answer** panel on /data, the API's `citation` block, and a download bundle's `README.md` and `SOURCES.md` also give the sources' licences. Read the licence before you republish a chart or table. OECD data, for example, is licensed under the OECD's terms and conditions, while the World Bank's International Debt Statistics have a Creative Commons Attribution licence.
