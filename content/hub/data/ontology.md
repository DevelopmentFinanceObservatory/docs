---
description: What the DFO's ontology defines, how the knowledge graph uses it to name every figure, and one OECD CRS record traced from its columns to a graph observation.
---

# The ontology and the knowledge graph

The DFO's ontology is its vocabulary of development finance concepts, each named, defined, and linked to the others. The ontology holds only concepts. The knowledge graph holds the figures and names every part of each one with a concept from the ontology. That shared vocabulary is why an OECD figure for Togo and a World Bank figure for Togo attach to the same country in the graph, and why the DFO can match the words of a question to the right series.

## What the ontology defines

The ontology covers classes of financing (flows, obligations, and positions), properties that describe them (purpose, type of finance, and netting basis, such as gross or net), and the publisher code lists those properties use. Those code lists include the OECD's Creditor Reporting System (CRS) codes and the World Bank's creditor and debtor types. The DFO is built on Data Commons, Google's open knowledge graph of public data. Where Data Commons already defines a concept, such as a country, the ontology uses that concept.

Each concept has an identifier, a label, a definition, other names people use for it, publisher codes, and relations to other concepts. Three examples from the graph:

- `FinancialFlow` ("financial flow"): "A transfer of resources from one party to another, or a change in what one owes the other." It is a kind of `FinancingEvent` ("a dated act of financing").
- `crsPurpose` ("CRS purpose"): "The activity's purpose stated as a CRS purpose code." It narrows `financingPurpose`, and its values are the codes of the CRS purpose list.
- `grantEquivalent` ("grant equivalent"): "A measure of the provider's effort: the amount effectively given through a transaction, equal to its face value multiplied by its grant element."

[Reading development finance figures](reading-figures.md) explains the measures the ontology defines, such as gross and net, in plain terms.

## One CRS record, traced

In 2008, France reported basic health care grants to Togo in the OECD's CRS. The DFO's CRS pipeline reads these columns:

| `donor_code` | `recipient_code` | `year` | `category` | `finance_t` | `aid_t` | `purpose_code` | `usd_disbursement` |
| ------------ | ---------------- | ------ | ---------- | ----------- | ------- | -------------- | ------------------ |
| 4            | 283              | 2008   | 10         | 110         | C01     | 12220          | 3.972527           |

In the OECD's terms, this record reports donor France, recipient Togo, flow 10 (official development assistance, or ODA), finance type 110 (standard grant), modality C01 (project-type intervention), purpose 12220 (basic health care), and 3.97 million US dollars disbursed. The pipeline maps each column into the graph, where every node and concept has an identifier called a dcid.

| CRS column         | Becomes                                          | dcid or value                                                     |
| ------------------ | ------------------------------------------------ | ----------------------------------------------------------------- |
| `donor_code`       | the entity in the `financingProvider` role       | `country/FRA`                                                     |
| `recipient_code`   | the entity in the `financingRecipient` role      | `country/TGO`                                                     |
| `category`         | the value of `crsTypeOfFlow`                     | `CRSTypeOfFlow10`                                                 |
| `finance_t`        | the value of `crsTypeOfFinance`                  | `CRSTypeOfFinance110`                                             |
| `aid_t`            | the value of `crsCooperationModality`            | `CRSCooperationModalityC01`                                       |
| `purpose_code`     | the value of `crsPurpose`                        | `CRSPurposeCode12220`                                             |
| `usd_disbursement` | the measure (a gross disbursement in US dollars) | `FinancialFlow`, `Disbursement`, `Gross`, `amount`, `CurrencyUSD` |
| `year`             | the observation date                             | `2008`                                                            |

The pipeline maps `donor_code` (4) and `recipient_code` (283) through the ontology's code table to the Data Commons country nodes `country/FRA` and `country/TGO`, so this figure links to the same Togo node as every other dataset about Togo. The coded columns become values of ontology properties, the amount column becomes a measure built from ontology concepts, and the unit, `CurrencyUSD`, goes on the observation.

The pipeline turns the CRS amount columns into four measures:

- `usd_disbursement` is a `FinancialFlow` with `financialFlowType` `Disbursement` and `nettingBasis` `Gross`, measured as an `amount`.
- `usd_disbursement` minus `usd_received` is the same flow with `nettingBasis` `Net`.
- `usd_commitment` is a `FinancialObligation` with `financialObligationType` `Commitment`, measured as an `amount`.
- `usd_grant_equiv` is a `FinancialFlow` with `financialFlowType` `Disbursement`, measured as a `grantEquivalent`.

### The statistical variable

The graph files each figure under a statistical variable, which defines one kind of measurement precisely enough that two values can be compared. The pipeline builds the variable's dcid from the measure and each code in a fixed order, ending in `Nominal` for current prices:

```
Amount_FinancialFlow_Gross_Disbursement_CRSTypeOfFlow10_CRSTypeOfFinance110_CRSCooperationModalityC01_CRSPurposeCode12220_Nominal
```

The graph labels this variable "Official development assistance gross disbursements for basic health care (standard grant, project-type intervention)", with the roles `financingProvider` and `financingRecipient`.

The variable carries the codes, and the observation carries the donor, recipient, and year. A question that leaves one code open, such as "ODA standard grants for basic health care from France to Togo", matches one variable for each modality France used, plus one for records with no modality.

### The observation

An observation records a single figure by combining the variable, the entities in their roles, the date, the value, the unit, and the provenance.

| Variable           | Provider      | Recipient     | Year | Value     | Unit          | Provenance                               |
| ------------------ | ------------- | ------------- | ---- | --------- | ------------- | ---------------------------------------- |
| the variable above | `country/FRA` | `country/TGO` | 2008 | 3,972,527 | `CurrencyUSD` | `provenance/OECDCreditorReportingSystem` |

In a download, the variable column is `stat_var` (the dcid with a `dcid:` prefix), the role columns are `financingProvider` and `financingRecipient`, and the year column is `time_period`.

`Nominal` at the end of the variable's dcid means current prices, the way the CRS reports them. [Methods](methods.md) explains how a request converts amounts to another currency or to constant prices.

The CRS reports 3.972527 in millions. [Where the numbers come from](where-the-numbers-come-from.md) explains the scaling and how the DFO sums records that share every code. The provenance records the publisher, the licence, and the last refresh, and links the figure to its source page on [Sources](/data/sources).

## Roles

A role is the position an entity holds on an observation. Each statistical variable declares its roles in `observationProperties`, and a download has one column per role. CRS variables declare `financingProvider` and `financingRecipient`. In the World Bank's International Debt Statistics (IDS), a country's total external debt declares only `financingRecipient`, and the same total by creditor adds `financingProvider`. A variable with no declared roles, such as a country's gross national income in the IDS, uses the Data Commons default, `observationAbout`.

A dataset spec maps those roles to flow axes, with the provider as `origin` and the recipient as `destination`. [Versions and snapshots](versions.md) shows a spec.

## Facets

The same figure can exist in more than one edition, reported by a different source, in a different unit, or measured by a different method. Each edition is a facet, defined by three axes: `provenance`, `unit`, and `measurementMethod`. The 2008 observation above has one facet, with provenance `provenance/OECDCreditorReportingSystem` and unit `CurrencyUSD`. That provenance node names the OECD (`dc/s/OrganisationForEconomicCo-operationAndDevelopmentOecd`) as publisher, the OECD terms and conditions as its licence, and the date of its last refresh.

When multiple facets cover the same observation, the Datasets API picks one. If the graph declares a default facet for the variable, the API uses it. Otherwise it picks the DFO's own facet when that facet covers at least as many of the requested places as the broadest base Data Commons facet, or else the facet that covers the most places.

## Who builds the graph

The DFO's pipelines build the statistical variables and observations. For the CRS, dbt (data build tool) SQL models map each coded column to its dcid, sum matching records, mint the variable's dcid and name, and write observations and a provenance node for loading into the graph. Every other source follows the same pattern with its own columns.

## Browse and query the ontology

The DFO team maintains the ontology in a public Wikibase at [developmentfinance.wikibase.cloud](https://developmentfinance.wikibase.cloud/wiki/Main_Page), which anyone can read, and compiles it into the graph's schema. To retrieve the full ontology in machine-readable form, use the Wikibase's [SPARQL query service](https://developmentfinance.wikibase.cloud/query/) or `GET /api/v1/graph/schema`, which lists every class, property, and code with its definition and parent:

```bash
curl -s https://developmentfinance.org/api/v1/graph/schema
```

You can look up any dcid on this page through the API:

```bash
curl -s https://developmentfinance.org/api/v1/graph/node/CRSPurposeCode12220
```

The response names the node, its kind, its label, and its types (for this code, kind `code`, label "basic health care (CRS Purpose)", and type `CRSPurposeCodeEnum`).
