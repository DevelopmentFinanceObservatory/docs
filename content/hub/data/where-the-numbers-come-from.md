---
description: How the DFO loads a number from its publisher's file, what the DFO changes, and how to check a DFO number against the source.
---

# Where the numbers come from

Every number in the DFO comes from a file released by an official body, such as the OECD, the IMF, or the World Bank, or from an estimate that ONE Data publishes. The DFO drops rows that would count money twice, sums record-level data into totals, scales amounts to full units, and gives a country or code the same identifier in every source. Apart from these steps, it keeps the numbers as the source reports them. A source's page on [Sources](/data/sources) shows the file the DFO loaded and lists every change, so you can check any number against its source.

## How data enters the DFO

The DFO's pipelines import the sources it curates, including the OECD's development finance statistics, the IMF's World Economic Outlook, the World Bank's International Debt Statistics, and ONE Data's estimates. Every day, the pipelines check the publishers' release markers for new releases. The marker is, for example, the version of the OECD's CRS bulk file or the month of the latest World Economic Outlook. A new marker starts the download. The pipeline checks the data, maps its codes, and loads the result into the graph. A failed check stops the release and leaves the previous release in the graph.

Other indicators come from the base Data Commons and the UN System Data Commons, whose teams import that data. These indicators skip the DFO's pipelines and follow their Commons' schedule. A source's page shows the Data Commons that last refreshed the data.

```mermaid
flowchart TD
    file["the publisher's file"]
    checks["checks<br/>a failed check stops the release"]
    prepared["prepared for the graph<br/>codes mapped, records summed, amounts in full units"]
    commons["base and UN System Data Commons<br/>imported by Data Commons"]
    knowledgeGraph["the knowledge graph"]
    surfaces["/data, DFO Studio, the API, and the MCP server"]
    file --> checks --> prepared --> knowledgeGraph
    commons --> knowledgeGraph
    knowledgeGraph --> surfaces
```

Both routes load data into one [knowledge graph](ontology.md). Search on [/data](/data), DFO Studio, the DFO API, and the DFO MCP server all query that graph, so a question gets the same numbers on all four.

## What the DFO changes

The examples below use the OECD's Creditor Reporting System (CRS), which records the individual aid activities that providers report. The [CRS Transformation Log](/data/sources/provenance/OECDCreditorReportingSystem?tab=log) lists every step.

- The DFO drops rows that would count the same money twice. For the CRS, that means providers' core contributions to multilateral organisations (`bi_multi` 2), which the OECD also counts in Members' Total Use of the Multilateral System.
- The DFO maps codes to shared identifiers. CRS purpose 12220 becomes `CRSPurposeCode12220`, and DAC donor code 4 becomes `country/FRA`, the same node every other source uses for France.
- The DFO sums records that share every coded column: year, provider, recipient, flow, finance type, modality, and purpose. The graph stores one number per indicator, place, and year. France's basic health care grants to Togo in one year and one modality therefore become one number, however many projects France reported. The agency, channel, and project of a record are only in the source file.
- For the CRS, the DFO derives net disbursements as gross disbursements minus amounts received back, with blanks as zero. A record with a repayment and no disbursement gives a negative number. The DFO keeps commitments, gross disbursements, and grant equivalents as reported.
- The DFO scales amounts to full units. The CRS reports in millions of US dollars, so 1.5 in the CRS file becomes 1,500,000 in the graph.

The DFO keeps currency and prices as the source reports them, which for the CRS is current US dollars. The DFO converts a number to another currency or to constant prices only when requested. [Reading development finance data](reading-development-finance-data.md) explains how.

## Check a number against its source

1. Open the number's source on [Sources](/data/sources). Its Overview gives the source data URL the DFO loaded, and **Visit Source** opens the publisher's page. Its Transformation Log lists every change. An indicator from base or UN System Data Commons skips the DFO's pipelines, so compare its numbers directly with the publisher's.
1. Download the source file and apply the steps in the Transformation Log, including dropped rows, code mappings, sums, and scaling.
1. Compare. The numbers match within rounding if the file is the release the DFO loaded. The page's last refresh date identifies that release. A number the publisher has revised since then will differ. [Updates and revisions](updates-and-revisions.md) explains how to make a version permanent so the numbers stay available.

### Check a CRS number

1. Download the CRS file from the source data URL on the [CRS Sources page](/data/sources/provenance/OECDCreditorReportingSystem).
1. Drop the rows where `bi_multi` is 2.
1. Keep the rows that match the number's year, provider, and recipient, along with every CRS code in the indicator: flow, finance type, modality, and purpose. On /data, the **About this answer** panel lists the indicator and its CRS codes. [The ontology and the knowledge graph](ontology.md) shows how an indicator's dcid contains its codes.
1. Sum the number's measure: `usd_disbursement` for gross disbursements, `usd_commitment` for commitments, `usd_grant_equiv` for grant equivalents, or `usd_disbursement` minus `usd_received` for net disbursements. For net disbursements, treat blanks as zero.
1. Multiply by a million.

## Differences to expect

A DFO number can differ from a published one for six common reasons.

- The DFO stores full units, while a source table in millions or billions shows the same number with fewer digits.
- A CRS total sums records, whereas an OECD headline table such as DAC1 reports totals the OECD compiled.
- CRS totals leave out `bi_multi` 2 rows.
- Gross disbursements, net disbursements, commitments, and grant equivalents are different measures for the same provider and year. [Reading development finance data](reading-development-finance-data.md) explains them.
- A number in constant prices depends on its base year.
- The publisher may have revised the number since the release the DFO loaded, or since someone published the number you are comparing with.

## What you can read yourself

The pipelines are open source at [DevelopmentFinanceObservatory/pipelines](https://github.com/DevelopmentFinanceObservatory/pipelines), including their code, transformation notes, and tests. They fetch OECD statistics with [ODA reader](../../oda_reader/index.md) and the World Economic Outlook with [IMF reader](../../imf-reader/index.md), and you can make the same calls yourself. The public [ontology](ontology.md) defines the concepts the graph uses.
