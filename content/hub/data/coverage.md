---
description: What data the DFO holds, where each part comes from, what it does not hold, and where to find each dataset's years and update schedule.
---

# What the DFO holds

The DFO holds development finance data on aid, other official flows, debt, and climate finance. It also holds the macroeconomic and social series needed to read those figures, such as GDP, population, and prices. [Sources](/data/sources) lists every dataset with its publisher, years covered, update cadence, and licence.

## Where the data comes from

First, the DFO's own pipelines import and build the datasets it curates:

- The OECD's DAC1, DAC2A, and DAC2B tables, Creditor Reporting System (CRS), and Climate-related Development Finance
- The IMF's World Economic Outlook
- The World Bank's International Debt Statistics
- Climate finance that parties report to the UNFCCC in their Biennial Transparency Reports
- Datasets that ONE Data (the team that runs the DFO) builds from those sources, such as climate finance estimates, an estimate of where donors' core contributions to multilateral organisations are spent, and the DFO's currency and price conversion tables

The DFO is built on Data Commons, Google's open knowledge graph of public data, and draws on two Data Commons besides its own. Second, the base Data Commons adds series from national statistics offices and international organisations, including the World Bank's World Development Indicators, the World Health Organization, and Eurostat. Third, the UN System Data Commons adds the SDG Global Database and series from UN agencies such as UNICEF, the ILO, UNHCR, and UNESCO. The DFO serves series from both Data Commons as each publishes them. [Where the numbers come from](where-the-numbers-come-from.md) explains what the DFO changes in the sources it imports itself.

## What it does not hold

- The DFO holds no TOSSD (Total Official Support for Sustainable Development) data. The [tossd-reader](../../tossd-reader/index.md) package reads it from the OECD.
- The DFO holds no project-level records. The CRS reports each aid activity, and the DFO sums CRS records by year, donor, recipient, and code. Agency, channel, and project name stay in the OECD's file.
- For subjects outside development finance and the economy, the DFO holds only what the base and UN System Data Commons provide. Coverage in those subjects is wide but uneven.

## Places, groups, and regions

The DFO covers countries, subnational places where a source reports them, UN regions and subregions, DAC aggregates, and groups such as the G7, the G20, the EU, and the OECD. Each source reports the places it chooses, so a country present in one dataset can be missing from another. Where a source declares the countries it covers, its page lists them under **Scope & Units**.

## Years and updates

Time spans vary by dataset, and some run into the future. The World Economic Outlook includes IMF projections, and the International Debt Statistics include projected debt service. [Known limitations](known-limitations.md) lists the datasets that run into the future. Each source's page gives its years covered, update cadence, and last refresh date. [Updates and revisions](updates-and-revisions.md) explains how a new release reaches the DFO.
