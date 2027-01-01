---
description: How the DFO stores amounts in the currency and prices its source reports, how a request converts them to another currency or to constant prices, and where an observation's provenance is recorded.
---

# Methods

The DFO stores every amount in the currency and prices its source reports. A data request can convert amounts to another currency, to constant prices, or to both. Every observation also has a provenance, the record of the source it came from. [The ontology and the knowledge graph](ontology.md) defines the terms this page uses: indicator, observation, role, facet, and provenance.

This page starts once a question has become a data request. [How the DFO answers a question](how-the-dfo-answers.md) covers that step, and [When the DFO cannot answer](when-it-cannot-answer.md) gives the reasons a question goes unanswered.

## Currency and prices

The OECD Creditor Reporting System (CRS) reports amounts in current US dollars, so the DFO stores them in current US dollars. France's 2008 basic health care grant to Togo has the unit `CurrencyUSD`, and its indicator's dcid ends in `Nominal`, which means current prices.

The CRS also publishes amounts in constant US dollars and in the provider's currency. The DFO stores only the current US dollar amount and converts it on request. You choose the currency, and for constant prices you also choose the base year. The OECD's constant dollars use a base year that changes with every release, and the published data does not record it.

## Request a conversion

To convert a dataset, post its id to `/v2/datasets` as `base`, with the target unit in `set.unit`. With `$DFO_API` and `$dataset` from [Call the API directly](../build/api.md):

```bash
curl -fsS "$DFO_API/datasets" \
  -H 'Content-Type: application/json' \
  -d '{"base":"'"$dataset"'","set":{"unit":{"currency":"EUR","prices":"constant","base_year":2023}}}' | jq -r .id
```

The response is a dataset with a different id, which you fetch like any other. A definition takes the same object in its top-level `unit`.

- `prices` is `current` or `constant`. `base_year` is required with `constant`.
- `currency` is an ISO 4217 code, such as `EUR`, or a role. With a role, a row converts to the currency of the entity in that role: `provider` for the provider or creditor, `recipient` for the recipient or debtor, and `place` for an indicator about one place, such as GDP.

This unit converts the rows to the recipient's currency at current prices:

```json
{ "currency": { "role": "recipient" }, "prices": "current" }
```

Converted rows include their unit. A download gives it in words in `unit_label`, and in the columns `currency`, `price_basis`, and, for constant prices, `base_year`. The version's `trace.conversions` gives the recipes that converted the indicators.

A converted dataset has a different `content_version`, because its rows differ from the unconverted rows. [Versions and snapshots](versions.md) explains what a `content_version` identifies.

## Conversion recipes

A conversion recipe sets three things for a source: the tables its amounts convert with, whose deflator applies, and which indicators convert. A deflator is a US-dollar price index, rebased to 100 in one base year. The DFO divides an amount by the deflator to give constant prices. A source's provenance gives its recipe. The DFO uses three:

| Recipe                | Sources                                        | Exchange rates and deflators | Deflator of                        | Converts                         |
| --------------------- | ---------------------------------------------- | ---------------------------- | ---------------------------------- | -------------------------------- |
| `ConversionRecipeDAC` | OECD DAC data, such as the CRS                 | ONE Conversion Tables (DAC)  | the provider                       | financial flows and obligations  |
| `ConversionRecipeIMF` | the IMF's World Economic Outlook (WEO)         | ONE Conversion Tables (IMF)  | the country the indicator is about | economic production, such as GDP |
| `ConversionRecipeIDS` | the World Bank's International Debt Statistics | ONE Conversion Tables (IMF)  | the recipient (the debtor)         | financial flows and obligations  |

Under `ConversionRecipeDAC`, France's grant to Togo converts with France's deflator. A provider with no row in the DAC deflator table, in any year, uses the DAC countries total. A provider that has a row but lacks one year has no deflator for that year.

The DFO publishes the ONE Conversion Tables (DAC) and (IMF). Their pages on [Sources](/data/sources) give the full method, for example the [Transformation Log of the DAC tables](/data/sources/provenance/ONEConversionTablesDAC?tab=log).

For an amount V in source currency S in year t, converted to currency T at constant prices of base year b, with the deflator of entity R:

```
V × (D[R, b] / D[R, t]) × X[T, b] / X[S, t]
```

D is the recipe's US dollar deflator, and X is the exchange rate in currency units per US dollar. At current prices the deflator term drops out and the rates for year t apply: V × X[T, t] / X[S, t].

## Refused conversions

The API refuses a conversion with status 422 and one of three codes. The refusal's `cause` gives the rule that failed.

- `recipe_not_declared`: the indicator cannot convert under its recipe.
  - `nominal_undeclared`: the indicator is not at current prices, so its dcid does not end in `Nominal`.
  - `recipe_undeclared`: the source's provenance does not give a recipe.
  - `stock_unsupported`: the indicator measures something the recipe does not convert, such as a stock of debt.
  - `role_undeclared`: the indicator's roles do not identify exactly one entity whose deflator the recipe uses.
- `rate_coverage_gap`: the tables lack what the conversion needs.
  - `rate_missing`: an exchange rate is missing for a requested year.
  - `currency_unmapped`: a conversion by role does not find a currency for any entity in the request.
  - `deflator_missing`: no row has a deflator, or a row has no entity in the deflator's role.
- `facet_binding_unsupported`: the requested unit is not a currency, or the requested currency is neither an ISO 4217 code nor a role.

## Rows left out or estimated

A conversion can succeed and leave out some rows:

- A row whose entity has no deflator in the row's year is left out. An entity with no deflator in the base year loses every row.
- In a conversion by role, the rows of an entity with no currency are left out.

Read the version's warnings and trace alongside the converted numbers. Check which source periods have an exchange rate and deflator before comparing totals. Use `GET /v2/datasets/{id}/versions/{cv}` to read the version you used.

## Provenance

A provenance records a source's publisher, licence, and last refresh date. The DFO's pipelines create provenances under `provenance/`, such as `provenance/OECDCreditorReportingSystem` for the CRS. Data from the base Data Commons has its Data Commons provenance, such as `dc/base/WorldDevelopmentIndicators` for the World Bank's World Development Indicators.

Pass a provenance's dcid as the `id` query parameter to see the graph's record. This example looks up the OECD Creditor Reporting System.

```bash
curl -fsSG https://developmentfinance.org/v2/graph/node/detail --data-urlencode 'id=provenance/OECDCreditorReportingSystem'
```

A download lists the provenances in its citation and in `SOURCES.md`. [The data bundle](bundle.md) shows both. The [Sources](/data/sources) page lists every source with its publisher, licence, and coverage.

<!-- TODO: every manifest includes the info diagnostic processing_level_undeclared, because no indicator in the graph declares a processing level. Explain it here once indicators declare one. -->

## Next

- [Versions and snapshots](versions.md) explains the `content_version` a conversion changes.
- [Cite the DFO](cite.md) gives the licences of the sources and how to credit them.
