---
description: Limitations of DFO data and what to check before publishing, including projections, partial years, overlapping sources, and conversions.
---

# Known limitations

The DFO curates and redistributes data, and checks new releases before loading them into the knowledge graph. Check the source's caveats and the DFO's processing steps before publishing or combining data.

## Some years are projections or incomplete

- The IMF's World Economic Outlook projects most indicators five years ahead.
- The World Bank's International Debt Statistics include projected repayments for future years.
- The OECD publishes preliminary data for the newest year of the CRS, DAC2A, and DAC2B before its full release.

Check the year against the source's page on [Sources](/data/sources) before reporting a number as final.

## Sources overlap

Several sources report the same money at different levels of detail. Add numbers within one source, and check differences in scope and method before comparing across sources.

- The OECD's DAC1, DAC2A, DAC2B, and CRS all report official flows. DAC1 gives provider totals, DAC2A and DAC2B split them by recipient, and the CRS reports individual activities.
- A provider's total built from the CRS counts its bilateral activities and leaves out core contributions to multilateral organisations, which DAC1 includes. ONE Data's Imputed Multilateral Sectors estimates where those contributions are spent.
- Climate finance data from the OECD's Climate-related Development Finance and from ONE Data includes other official flows alongside ODA. Climate finance sources use different counting methods. Check the method on its page in [Sources](/data/sources) before combining or comparing climate data.

## The DFO selects one facet per indicator

An indicator can have several facets, from different sources, in different units, or by different methods. Check the **About this answer** panel on [/data](/data) to see which source the DFO used and why.

## Indicators from Data Commons

The DFO serves indicators from the base Data Commons and the UN System Data Commons as those Commons publish them. A source's page on [Sources](/data/sources) gives its publisher, licence, and last refresh.

## Conversions can drop rows or use projections

- Constant-price conversions drop a place's rows in any year with no deflator for that place, and return `deflator_missing_omitted` with a count.
- Conversions into local currencies drop places that lack a single currency and return `currency_unmapped_omitted`.
- Conversions that use a projected rate or deflator convert the numbers and mark them under `caveats.estimated` in the version's description record. A version stored earlier can also list `deflator_projected` under `warnings`.

An API result lists the two omission warnings under `warnings`, and /data does not show them. Check for all three cases before publishing converted numbers. [Reading development finance data](reading-development-finance-data.md) explains how conversions work.

## DFO Studio can misread a question

The DFO turns the words of a question into places, indicators, and years. A name can match the wrong place or a group with different members, and an indicator can match a similar indicator with a different definition. On [/data](/data), check the search sentence to see how the DFO interpreted your words, and correct any interpretation before using the data.

[How the DFO answers a question](how-the-dfo-answers.md) shows which steps use a language model, and [When the DFO cannot answer](when-it-cannot-answer.md) gives the reasons a question goes unanswered and what to change.
