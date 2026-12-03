---
description: Where DFO figures can mislead and what to check before publishing, including projections, partial years, overlapping datasets, and conversions.
---

# Known limitations

A DFO figure starts from its publisher's figure. Check both the source's caveats and the DFO's processing choices before publishing or combining figures.

## Some years are projections or incomplete

- The IMF's World Economic Outlook projects most series five years ahead.
- The World Bank's International Debt Statistics include projected repayments for future years.
- The OECD publishes preliminary data for the newest year of the CRS, DAC2A, and DAC2B before its full release. Where the DFO holds that year, its reporting is partial, so totals for it can rise later.

Projected and incomplete years hold forecasts or partial counts. Check the year against the source's page on [Sources](/data/sources) before reporting a figure as an outcome.

## Datasets overlap

Several datasets report the same money at different levels of detail. Add figures within one dataset, and check differences in scope and method before comparing across datasets.

- The OECD's DAC1, DAC2A, DAC2B, and CRS all report official flows. DAC1 gives donor totals, DAC2A and DAC2B split them by recipient, and the CRS reports each activity.
- A donor's total built from the CRS counts its bilateral activities and leaves out core contributions to multilateral organisations, which DAC1 includes. ONE Data's Imputed Multilateral Sectors estimates where those contributions are spent.
- Climate finance figures from the OECD's Climate-related Development Finance and from ONE Data include other official flows alongside ODA, so they cover flows beyond aid. Each climate finance dataset uses its own counting method. Check the method on its page in [Sources](/data/sources) before combining or comparing climate figures.

## The DFO picks one edition of a series

A series can come from more than one source, unit, or method. When it does, the DFO serves one edition, so a DFO figure can differ from another release such as a national statistics office's own publication. Check the **About this answer** panel on [/data](/data) to see which source the DFO used and why.

## Series passed through from Data Commons

Series from the base Data Commons and the UN System Data Commons reach the DFO as their Commons publish them. They bypass the DFO's pipelines and skip the checks in [Where the numbers come from](where-the-numbers-come-from.md). A source's page on [Sources](/data/sources) names the Data Commons that refreshed it. When the UN System Data Commons fails to respond, a result can omit UN data for some places. On [/data](/data), the result says the data is not available, and an API result carries `un_system_unavailable` under `warnings`. Check the original source for any figure from a Data Commons series.

## Totals hide the records behind them

The DFO stores one number per series, place, and year. For the CRS, the agency, channel, and project behind each total stay in the OECD's file. A change in a total can come from one large project or many small ones, so check the OECD's records before attributing that change to a single project, agency, or channel.

## Conversions can drop rows or use projections

- Constant-price conversions drop a place in any year missing from its deflator table and return `deflator_missing_omitted` with a count.
- Conversions into each place's own currency drop places that lack a single currency and return `currency_unmapped_omitted`.
- Conversions that use a projected rate or deflator convert the figures and return `deflator_projected`.

An API result lists these warnings under `warnings`, and /data does not show them. Check for all three before publishing converted figures. [Reading development finance figures](reading-figures.md) explains how conversions work.

## The DFO can misread a question

The DFO turns the words of a question into places, measures, and years. A name can match the wrong place or a group with different members, and a measure can match a near neighbour. On [/data](/data), check the search sentence to see how each word was read, and change any reading before using the figure.
