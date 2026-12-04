---
description: The files in a DFO dataset download, what they contain, and how to get the same dataset again.
---

# The data bundle

The examples come from one download of ODA standard grants for basic health care from France to Togo, `spec_19e75bf0f03c57ec5445816962ae3896` at `cv_bb41020eae566cb1de761425ac5cd493`. [Versions and snapshots](versions.md) explains the two ids.

A bundle is a download that contains the data file and the files a reader needs to interpret, cite, and fetch the data again. It follows the [Frictionless Data Package v2](https://datapackage.org/) standard, which describes a dataset's files, fields, and sources in `datapackage.json`.

Downloads are bundled by default. The CSV bundle for this dataset contains these files:

```
dfo_oecd-creditor-reporting-system_<YYYY-MM-DD>_csv_bb4102.zip
├── README.md
├── data/oecd-creditor-reporting-system.csv
├── data/codes.csv
├── SOURCES.md
├── CITATION.cff
└── datapackage.json
```

## File names

| File                            | Name                                                             |
| ------------------------------- | ---------------------------------------------------------------- |
| Bundle                          | `dfo_<sources>_<YYYY-MM-DD>_<format>_<version>.zip`              |
| Table without a bundle          | `dfo_<sources>_<YYYY-MM-DD>_<version>.<ext>`                     |
| Summary per indicator and place | `dfo_<sources>_<YYYY-MM-DD>_series-statistics_<version>.parquet` |
| Studio card export              | `dfo_<card-title>_<YYYY-MM-DD>_<format>_r<revision>.zip`         |

`<sources>` is the slug of the source names: `oecd-creditor-reporting-system` for one source, `<a>-and-<b>` for two, and `<a>-and-<n>-more` for more. `<YYYY-MM-DD>` is the UTC date the DFO first prepared that version. It stays the same when the DFO rebuilds the files. `<version>` is the first six characters of the `content_version` after `cv_`. A Studio card export's name uses the card's title and revision number.

## `README.md`

This file lists the bundle's files and columns, gives the licence and the citation, and lists the ways to fetch the data again.

## `data/<slug>.<ext>`

A row is one observation. The file is `.csv`, `.xlsx`, or `.parquet`, depending on the `format` option, and `<slug>` comes from the source names. Role, classification, unit, method, and provenance columns have a `_label` column beside them with the code's name. The README describes every column.

```
stat_var,financingProvider,financingProvider_label,financingRecipient,financingRecipient_label,crsCooperationModality,crsCooperationModality_label,…,time_period,value,unit,unit_label,currency,price_basis,base_year,measurementMethod,measurementMethod_label,provenance,provenance_label
dcid:Amount_FinancialFlow_Gross_Disbursement_CRSTypeOfFlow10_CRSTypeOfFinance110_CRSCooperationModalityC01_CRSPurposeCode12220_Nominal,country/FRA,France,country/TGO,Togo,CRSCooperationModalityC01,project-type intervention,…,2008,3972527.0,CurrencyUSD,Current US dollars,USD,current,,,,provenance/OECDCreditorReportingSystem,OECD Creditor Reporting System (CRS)
…
```

| Column                                 | Content                                                                                |
| -------------------------------------- | -------------------------------------------------------------------------------------- |
| `stat_var`                             | The indicator's dcid, with a `dcid:` prefix.                                           |
| one column per role                    | The entity dcid in that role, here `financingProvider` and `financingRecipient`.       |
| one column per classification          | The indicator's value for a classification property, such as `crsPurpose`.             |
| `time_period`                          | The observation date.                                                                  |
| `value`                                | The number.                                                                            |
| `unit`                                 | The unit dcid, here `CurrencyUSD`.                                                     |
| `currency`, `price_basis`, `base_year` | The unit's parts: the currency's ISO code, `current` or `constant`, and the base year. |
| `measurementMethod`                    | The facet's measurement method, empty when the source declares none.                   |
| `provenance`                           | The facet's provenance dcid.                                                           |

## `data/codes.csv`

The label of every code in the data file, such as France for `country/FRA`. `datapackage.json` links the code columns to this file with a foreign key. The file is absent when the table has no codes.

## `SOURCES.md`

Every source's publisher, licence, attribution text, and update cadence, and the steps the DFO applied to its data.

## `datapackage.json`

The descriptor follows the Data Package v2 profile. It lists one resource per data file, the sources and licences, and a `dfo` property with the spec and the call that reproduces the bundle.

| Property                  | Content                                                                                                                                                      |
| ------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `$schema`                 | The Data Package v2 profile URL.                                                                                                                             |
| `resources[]`             | One entry per data file: `name`, `path`, `mediatype`, `bytes`, `hash` (the file's SHA-256), an inline Table Schema, and the file's `sources` and `licenses`. |
| `resources[].profile`     | `tabular-data-resource`, written beside `type` so Data Package v1 readers, such as the R `frictionless` package, can open the bundle.                        |
| `schema.foreignKeys`      | The links from code columns to `data/codes.csv`.                                                                                                             |
| `licenses[]`, `sources[]` | The distinct licences and sources across all resources.                                                                                                      |
| `contributors[]`          | The DFO as curator and contact, and the sources' publishers as creators.                                                                                     |
| `dfo.spec`                | The canonical spec, verbatim.                                                                                                                                |
| `dfo.content_version`     | The `content_version` of the rows in the bundle.                                                                                                             |
| `dfo.links`               | Links to this version, the latest data, the dataset's page on the website, and the sources' documentation.                                                   |
| `dfo.reproducing_call`    | The API call that rebuilds the dataset: `method`, `url` and `options`. See below.                                                                            |

## `CITATION.cff`

A [Citation File Format](https://citation-file-format.github.io/) (CFF) 1.2.0 file, written in YAML. CFF is a standard format for machine-readable citations. The DFO is the author of the extract. Publishers appear as references with their licence, link, and attribution text. To cite the data in a report, use a snapshot link in the form [Cite the DFO](cite.md) gives.

## Licences

`SOURCES.md` gives the sources' licences, and `datapackage.json` records it on the resource and in the package-level `licenses`. A source's licence is also on its page on [Sources](/data/sources). The licence of the OECD Creditor Reporting System (CRS), for example, is the [OECD Terms and Conditions](https://www.oecd.org/en/about/terms-conditions.html).

## Get the data again

The README lists the ways to get the data again.

- On the website, the dataset page for this version. The README prints the link when the bundle is for a single dataset and the website serves it.
- The exact version, from the snapshot route `GET /api/v1/datasets/{spec_id}/{content_version}`, which lists a download link per file. The DFO keeps files fetched through the API for at least 30 days from when they were made.
- The latest data for the same spec, from `GET /api/v1/datasets/{spec_id}`, with the bundle's options as query parameters.
- A rebuild, by sending the request body the README prints to `POST /api/v1/datasets`.

`dfo.reproducing_call` in `datapackage.json` gives the latest-data route and its options. A GET to that route fetches the spec, runs it against the live graph, and returns the latest `content_version`. If it matches the bundle's, the data is unchanged. The [SDK quickstart](../start/quickstart.md#check-whether-the-data-changed) runs the same check from Python or TypeScript, and [Versions and snapshots](versions.md) explains what a different `content_version` means.

## Next

- [Use a download in your code](../build/use-a-download-in-code.md) loads a downloaded file into pandas or R and keeps the citation with the results.
- [Versions and snapshots](versions.md) explains the `spec_id` and the `content_version` that the file name abbreviates.
