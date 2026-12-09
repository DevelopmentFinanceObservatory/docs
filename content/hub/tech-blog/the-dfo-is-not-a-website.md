---
description: You are probably reading this on the DFO website. But as I like to remind everyone, the DFO is not a website (nor an AI chatbot).
template: essay
date: "2026-12-09"
author: Jorge Rivera
---

# The DFO is not a website

Why build yet another data platform? After all, development finance data is open and available online.

The data portals of many agencies have got a lot better in recent years. Their websites are nicer and faster. APIs are easier to use and many are introducing dashboards and AI tools.

All good news - but the complexity for end users of the data hasn't necessarily decreased.

Answering questions often requires looking at data from different publishers. Today, that still means investing considerable time and resources getting and wrangling data. AI is helping to make that process less painful, but it isn't solving the underlying fragmentation and friction.

It's normal for data publishers to develop bespoke tools and products for their data. It's then also normal for them to want their data to be used through their tools and platforms.

But reducing friction and fragmentation is only possible if we develop platforms, tools and products that work [across publishers][^across]. To be used, and to be truly useful, open data needs to be easy to access, easy to understand, and easy to link to other datasets.

We shouldn't need to reinvent the wheel with every new report or dashboard, or for every critical decision. In the end, the foundational work boils down to getting data, cleaning it, linking it, and serving it at the right time and in the right format.

That's why we built the DFO as data infrastructure. That means we're dealing with the complexity of the data once, for the whole sector.

Success isn't about visits to a nice-looking website we built. It also isn't about having a database with billions of data points that aren't used.

Our incentives revolve around helping users use and understand development finance data - wherever it comes from.

## A new way to access data

Natural language is becoming the primary way to find and reason through data. Users now expect to describe the numbers they need and for tools to figure out how to match their query to the right data.

Portals that require a tutorial to use, or which make users click through endless filters and drop-downs, are destined to become obsolete.

A key selling point of dashboards used to be that they had curated data visualisations and key numbers. A lot of work went into trying to show the right data in the right way. But 'right' is relative - it's different for different users, and it evolves over time.

The value of prepackaged solutions - from lengthy PDF reports to interactive dashboards - is quickly declining. Especially in a world where people can analyse data, compute insights, and create interactive visualisations in minutes (if working with clean data).

In that context, how can data infrastructure be useful?

## All about the building blocks

```figure
wide: figures/fig1.svg
narrow: figures/fig1-narrow.svg
alt: A frame labelled The DFO holds six building blocks (data, ontology, knowledge graph, retrieval engine, analytical capabilities, domain knowledge), and the website, DFO Studio, the SDKs and AI connectors reach them from outside.
stepped: true
```

1. We extract data with open-source tooling and translate it into one schema, documenting every step.
1. The data goes into a Data Commons knowledge graph, federated with Data Commons by Google and the UN System Data Commons.
1. The ontology defines development finance concepts and how they relate.
1. The retrieval engine allows users to get to the right data, from any source, using natural language.
1. Analytical tools help users correctly and reliably run analysis across indicators and sources.
1. Domain knowledge, packaged as Agent Skills, gives AI assistants the methods, definitions, and caveats to use the data appropriately.
1. The website, DFO Studio, the SDKs and AI connectors all use the same building blocks to reach users wherever they work.

### The data

We invest a lot of time and effort curating, reconciling and joining the key development finance datasets.

We develop open-source tools to extract the data (like [oda-reader](/docs/tools/oda-reader), [imf-reader](/docs/tools/imf-reader), [tossd-reader](/docs/tools/tossd-reader)), translate it to the Data Commons schema ([our tools](/docs/tools/dcp-tools) for that are also open), and store it in our knowledge graph (being transparent about every transformation step, see [the CRS](/data/sources/provenance/OECDCreditorReportingSystem?tab=log) for an example).

We do this work openly and at scale so others don't have to. Most users should only care that the data is always available, up to date, and that they can trust it, just like what they would get by going to individual data portals.

### The knowledge graph

As [R. V. Guha](https://arxiv.org/abs/2309.13054) and others wrote about Data Commons, combining sources forces every user to reconcile schemas, formats, and assumptions. That work is time-consuming, tedious, repetitive and costly.

In an ideal world, all data providers would publish using the same formats, codes, and schema. But history, institutional dynamics, and preferences make that unlikely.

That's why we've built the DFO on [Data Commons](https://datacommons.org).

It provides us with a shared vocabulary to describe and link the data, and an infrastructure to query and serve it at scale.

Data Commons works as a distributed network of knowledge graphs, which use the same schema and can behave as a single graph.

Working with development finance data effectively means having access to additional macroeconomic, demographic, or development data. So the DFO federates data from [Data Commons by Google](https://datacommons.org) and the [UN System Data Commons](https://data.un.org). This means that our users have direct access to data from nearly 100 [different sources](/data/sources).

### The ontology

We are building an open-source development finance [ontology](../data/ontology.md).

One of the hardest parts about working with development finance data is figuring out what things mean, how data from one publisher relates to data from another, and the right ways to interpret and use it.

The ontology defines key development finance concepts and their relationships. This includes things like specifying that a grant is a type of finance, and that a financial flow is a transfer of resources from one party to another.

```figure
wide: figures/fig2.svg
narrow: figures/fig2-narrow.svg
alt: Publishers' codes from the World Bank and the OECD CRS, such as country code TGO and finance type 110, map to shared ontology concepts such as Togo, standard grant and gross disbursement, which in turn link to broader concepts such as grant and financial flow.
```

This means that an OECD number for Togo and another from the World Bank for Togo are connected to the same country automatically. And that gross and net disbursements are interpreted as distinct measures of aid flows and aren't accidentally mixed in charts or analysis.

### The retrieval engine

The DFO would be unusable if every query was met with a wall of potentially useful indicators.

In development finance, finding the right data often requires domain expertise. There are many different 'correct' ways to answer a question (see [this](../data/reading-development-finance-data.md) to get an idea).

And sometimes, the right answer isn't neatly contained in a single indicator and may require getting [a lot of data][^excel].

So for the DFO we needed to create a new way to help users find their way from a need expressed in natural language, to the right dataset - composed of one or more indicators from one or more sources.

```figure
wide: figures/fig3.svg
narrow: figures/fig3-narrow.svg
alt: A request for France's basic health care grants to Togo is broken into topic, provider and recipient, matched to a region of the knowledge graph, and played back so the user can narrow it, then used in tools, DFO Studio, an AI assistant or a download.
```

We take a query and break it down into its parts: the topic or indicator, the places (and any roles they play, like provider or debtor), dates, units and sources. We then match that information to a specific 'region' of the knowledge graph. That region may contain one or more indicators (depending on how specific the query was). Then we play back what we understood, based on what we have, together with options to further specify or narrow the resulting data. Users can take the results and use our tools, DFO Studio or their AI assistant to analyse it, or they can download it.

### Analytical capabilities

Getting the right answer is not only about having the right data. There are many things one can get wrong, especially when working across datasets.

To be truly effective not just at providing data but helping users actually use it, we must provide the right analytical tooling.

It starts with basic analytical tools (like sums, averages, growth rates, rankings, shares, ratios, joins across datasets) which check that they are applied correctly (eg. that units aren't mixed and indicators are compatible). It's also about tools to replicate the canonical analyses and calculations that are used in our sector (an area we will work on in 2027).

This is especially true as more and more analysis is being performed by AI models, which can write their own analytical code. In that context, knowing that your analysis is replicable is particularly important. It's hard to trust a number that changes based on which AI provider computed it.

### Domain knowledge

The DFO is built by a team who have spent their careers working on development finance and open data.

I think this matters because we've experienced all of the challenges we're trying to solve. But also because we know that data without the right context and care can lead to wrong conclusions.

In a future where AI is a key partner in how we work with, and analyse, data, we must make sure that domain expertise is not fully or blindly delegated to models.

That is why we package [domain knowledge](/docs/skills/oda-dac1) in the open Agent Skills format. These Skills give an AI assistant the methods, definitions, caveats, and guidance it needs to use the data correctly and follow best practice.

In practice this may mean helping a model understand when it should use grant equivalents or gross disbursements, or what data is included in a particular dataset, or what not to add up to avoid double counting.

Our initial library of Skills covers sources like OECD DAC tables and CRS, the World Bank's International Debt Statistics, and the IMF World Economic Outlook, and concepts like ODA measures and debt sustainability.

## Building _with_ the DFO

Besides reminding everyone that the DFO is not a website, I also tell our team that our objective is for people to build _with_ the DFO, not just _on_ the DFO.

This means changing our focus away from promoting our website and trying to get people on it. Instead our focus should be to make sure that our building blocks can help people do their work in a better way, and to allow them to do things they couldn't do before - wherever they prefer to work.

Standard web analytics reward the wrong behaviour in this context. For example, DFO Studio exists to shorten the path from a question to a number. A metric like 'time on site' rises when Studio is slow or confusing.

So I challenge our team to focus on who uses which of our data, through which means, whether they come back, and if our data can be trusted.

The DFO website uses the same building blocks I described above. For example, DFO Studio calls the same tools that we make available via the [DFO MCP server](../start/connect-an-assistant.md).

Next, we want to partner with others and help them use the DFO infrastructure for their own work. That can be to produce analysis, to build a dashboard, or to create an AI agent focused on a specific domain. In the end, it should be as simple as mixing and matching all the ingredients we are building.

&#160;

So you see, the DFO is not (just) a website. Though we've also built a nice website to get you started.

[^across]: [SDMX](https://sdmx.org) is a great example that it can be done, as is the [UN System Data Commons](https://data.un.org).

[^excel]: Sometimes too much for a tool like Excel to open at once.
