---
description: What the DFO's ontology defines, how the knowledge graph uses it for every part of an observation, and one OECD CRS record traced from its columns to a graph observation.
---

# The ontology and the knowledge graph

The DFO's ontology defines the development finance concepts the DFO uses and how they relate. For example, it defines a standard grant and records that a standard grant is a type of finance. The knowledge graph stores observations, and the parts of an observation, such as the provider, the recipient, and what is measured, are concepts from the ontology. Because every source uses the same concepts, an OECD observation for Togo and a World Bank observation for Togo link to the same country node. The same concepts let the DFO match the words of a question to an indicator.

## What the ontology defines

The ontology covers:

- classes of financing: flows, obligations, and positions
- properties that describe them: purpose, type of finance, and netting basis, such as gross or net
- the publisher code lists those properties use

Those code lists include the OECD's Creditor Reporting System (CRS) codes and the World Bank's creditor and debtor types. The DFO is built on Data Commons, Google's open knowledge graph of public data, so where Data Commons already defines a concept, such as a country, the ontology uses that concept.

A concept has an identifier, a label, a definition, alternative labels, publisher codes, and relations to other concepts. Three examples from the graph:

- `FinancialFlow` ("financial flow"): "A transfer of resources from one party to another, or a change in what one owes the other." It is a kind of `FinancingEvent` ("a dated act of financing").
- `crsPurpose` ("CRS purpose"): "The activity's purpose stated as a CRS purpose code." It is a narrower form of `financingPurpose`, and its values are the codes in the CRS purpose list.
- `grantEquivalent` ("grant equivalent"): "A measure of the provider's effort: the amount effectively given through a transaction, equal to its face value multiplied by its grant element."

[Reading development finance data](reading-development-finance-data.md) explains the measures the ontology defines, such as gross and net, in plain terms.

## One CRS record, traced

In 2008, France reported basic health care grants to Togo in the OECD's CRS. The DFO's CRS pipeline loads these columns:

| `donor_code` | `recipient_code` | `year` | `category` | `finance_t` | `aid_t` | `purpose_code` | `usd_disbursement` |
| ------------ | ---------------- | ------ | ---------- | ----------- | ------- | -------------- | ------------------ |
| 4            | 283              | 2008   | 10         | 110         | C01     | 12220          | 3.972527           |

In the OECD's terms, this record reports:

- provider France and recipient Togo
- flow 10 (official development assistance, or ODA)
- finance type 110 (standard grant)
- modality C01 (project-type intervention)
- purpose 12220 (basic health care)
- 3.97 million US dollars disbursed

The pipeline maps the columns into the graph, where every node and concept has an identifier called a dcid (Data Commons ID).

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

The ontology's code table turns provider code 4 into `country/FRA` and recipient code 283 into `country/TGO`, the Data Commons country nodes that every other source uses for France and Togo.

The pipeline turns the CRS amount columns into four measures:

- `usd_disbursement` is a `FinancialFlow` with `financialFlowType` `Disbursement` and `nettingBasis` `Gross`, measured as an `amount`.
- `usd_disbursement` minus `usd_received` is the same flow with `nettingBasis` `Net`.
- `usd_commitment` is a `FinancialObligation` with `financialObligationType` `Commitment`, measured as an `amount`.
- `usd_grant_equiv` is a `FinancialFlow` with `financialFlowType` `Disbursement`, measured as a `grantEquivalent`.

### The statistical variable

Every observation in the graph has a statistical variable, which defines exactly what the number measures. Two numbers with the same statistical variable measure the same thing, such as France's and Germany's basic health care grants to Togo in 2008, so you can compare them. The rest of these docs call a statistical variable an indicator. The pipeline builds the statistical variable's dcid from the measure and the codes, in a fixed order, ending in `Nominal` for current prices:

```
Amount_FinancialFlow_Gross_Disbursement_CRSTypeOfFlow10_CRSTypeOfFinance110_CRSCooperationModalityC01_CRSPurposeCode12220_Nominal
```

Its label is "Official development assistance gross disbursements for basic health care (standard grant, project-type intervention)", and its roles are `financingProvider` and `financingRecipient`.

The statistical variable has the codes, and the observation has the provider, recipient, and year. A question can leave one code open. "ODA standard grants for basic health care from France to Togo" leaves the modality open, so it matches one statistical variable per modality France used, plus one for records with no modality.

### The observation

An observation is one number for a statistical variable, with the entities in their roles, the date, the unit, and the provenance.

| Statistical variable           | Provider      | Recipient     | Year | Value     | Unit          | Provenance                               |
| ------------------------------ | ------------- | ------------- | ---- | --------- | ------------- | ---------------------------------------- |
| the statistical variable above | `country/FRA` | `country/TGO` | 2008 | 3,972,527 | `CurrencyUSD` | `provenance/OECDCreditorReportingSystem` |

In a download, the statistical variable column is `stat_var` (the dcid with a `dcid:` prefix), the role columns are `financingProvider` and `financingRecipient`, and the year column is `time_period`.

[Methods](methods.md) explains how a request converts these current-price amounts to another currency or to constant prices.

The CRS reports 3.972527 in millions of US dollars. [Where the numbers come from](where-the-numbers-come-from.md) explains the scaling and how the DFO sums records that share every code.

## Roles

A role is an entity's function in an observation, such as the provider or the recipient of a flow. A statistical variable declares its roles in `observationProperties`, and a download has one column per role. CRS statistical variables declare `financingProvider` and `financingRecipient`. In the World Bank's International Debt Statistics (IDS), the statistical variable for a country's total external debt declares only `financingRecipient`. The same total by creditor adds `financingProvider`. A statistical variable with no declared roles, such as a country's gross national income in the IDS, uses the Data Commons default, `observationAbout`.

A spec (the data request a `spec_id` identifies) maps those roles to flow axes, with the provider as `origin` and the recipient as `destination`. [Versions and snapshots](versions.md) shows a spec.

## Facets

The same statistical variable, entity, and date can have observations from different provenances, in different units, or by different measurement methods. A combination of `provenance`, `unit`, and `measurementMethod` is a facet. The 2008 observation above has one facet, with provenance `provenance/OECDCreditorReportingSystem` and unit `CurrencyUSD`. That provenance node gives the OECD (`dc/s/OrganisationForEconomicCo-operationAndDevelopmentOecd`) as publisher, the OECD terms and conditions as its licence, and the date of its last refresh. Every provenance has a page on [Sources](/data/sources) with the same details.

When several facets have an observation for the same entity and date, the Datasets API selects one. If the graph declares a default facet for the statistical variable, the API uses it. Otherwise the API selects the DFO's facet when that facet covers at least as many of the requested places as the broadest base Data Commons facet. Failing that, it selects the facet that covers the most places.

## Who builds the graph

The DFO's pipelines build the statistical variables and observations. For the CRS, dbt (data build tool) SQL models:

- map the coded columns to their dcids
- sum matching records
- create the statistical variable's dcid and name
- write observations and a provenance node for loading into the graph

Every other source goes through the same steps with its columns.

## Browse and query the ontology

The DFO team maintains the ontology in a public Wikibase at [developmentfinance.wikibase.cloud](https://developmentfinance.wikibase.cloud/wiki/Main_Page), which anyone can read. The team compiles the ontology into the graph's schema. To fetch the full ontology in machine-readable form, use the Wikibase's [SPARQL query service](https://developmentfinance.wikibase.cloud/query/) or `GET /api/v1/graph/schema`, which lists every class, property, and code with its definition and parent:

```bash
curl -s https://developmentfinance.org/api/v1/graph/schema
```

You can look up any dcid on this page through the API:

```bash
curl -s https://developmentfinance.org/api/v1/graph/node/CRSPurposeCode12220
```

For this code, the response gives the kind `code`, the label "basic health care (CRS Purpose)", and the type `CRSPurposeCodeEnum`.
