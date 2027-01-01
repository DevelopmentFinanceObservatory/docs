---
description: The files in a DFO dataset download, what they contain, and how to get the same dataset again.
---

# The data bundle

The examples come from one download of ODA grants for basic health care from France to Togo, `spec_8b323d98915441571f0e1080bdf16a97` at `cv_236e760ab61f6ac5cc3c127f87d8b5d4`. [Versions and snapshots](versions.md) explains the two ids.

A bundle is a download that contains the data file and the files a reader needs to interpret, cite, and fetch the data again. It follows the [Frictionless Data Package v2](https://datapackage.org/) standard, which describes a dataset's files, fields, and sources in `datapackage.json`.

The bundle for this dataset contains these files:

```
cv_236e760ab61f6ac5cc3c127f87d8b5d4.zip
├── README.md
├── data/oecd-creditor-reporting-system.csv
├── data/codes.csv
├── SOURCES.md
├── CITATION.cff
├── datapackage.json
├── definition.json
└── request.json
```

## File names

| File                    | Name                                                     |
| ----------------------- | -------------------------------------------------------- |
| Bundle                  | `<version>.zip`                                          |
| Table without a bundle  | `<version>.<ext>`                                        |
| CSV with chosen columns | `<version>-selected-columns.csv`                         |
| Studio card export      | `dfo_<card-title>_<YYYY-MM-DD>_<format>_r<revision>.zip` |

`<version>` is the version's full id, which starts with `cv_`. A Studio card export's name uses the card's title and revision number.

## `README.md`

This file lists the bundle's files and columns, gives the licence and the citation, and lists the ways to fetch the data again.

## `data/<slug>.csv`

A row is one observation. The file is a CSV. To get the same rows as Excel or Parquet, download the table without a bundle. The Excel file has a second sheet, `sources`, with the publisher, attribution text, licence, and page of every source. `<slug>` comes from the source names: `oecd-creditor-reporting-system` for one source, `<a>-and-<b>` for two, and `<a>-and-<n>-more` for more. The label and code columns come after the data columns. The README lists every column.

```
stat_var,financingProvider,financingRecipient,time_period,value,unit,measurementMethod,provenance,status,stat_var_label,financingProvider_label,financingProvider_code,financingProvider_code_system,…,unit_label,measurementMethod_label,provenance_label
Amount_FinancialFlow_Gross_Disbursement_CRSTypeOfFlow10_CRSTypeOfFinance110_CRSCooperationModalityB01_CRSPurposeCode12220_Nominal,country/FRA,country/TGO,2019,8284.0,CurrencyUSD,,provenance/OECDCreditorReportingSystem,,"Official development assistance gross disbursements for basic health care (standard grant, …)",France,FRA,iso3166-1-alpha3,…,Current US dollars,,OECD Creditor Reporting System (CRS)
…
```

| Column                                      | Content                                                                                                                                                                                                                                |
| ------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `stat_var`                                  | The indicator's dcid, without a `dcid:` prefix.                                                                                                                                                                                        |
| one column per role                         | The entity dcid in that role, here `financingProvider` and `financingRecipient`.                                                                                                                                                       |
| `time_period`                               | The observation date.                                                                                                                                                                                                                  |
| `value`                                     | The number.                                                                                                                                                                                                                            |
| `unit`                                      | The unit dcid, here `CurrencyUSD`. The currency of a converted amount is in the same form, such as `CurrencyEUR`. The unit of a ratio, such as an amount per person, joins two codes with a slash, such as `CurrencyUSD/Count_Person`. |
| `measurementMethod`                         | The facet's measurement method, empty when the source declares none.                                                                                                                                                                   |
| `provenance`                                | The facet's provenance dcid.                                                                                                                                                                                                           |
| `status`                                    | Reserved for a flag from the source. Always empty.                                                                                                                                                                                     |
| `<column>_label`                            | The name of the indicator, role entity, unit, method, or provenance.                                                                                                                                                                   |
| `<role>_code`, `<role>_code_system`         | The entity's standard code and the system it belongs to, here `FRA` and `iso3166-1-alpha3`.                                                                                                                                            |
| `<role>_type`, `<role>_party_…`             | The entity's type, and for a provider or recipient whether it is a single party or a total.                                                                                                                                            |
| one column per breakdown, with its `_label` | The code of the row in that breakdown of the indicator, here `crsPurpose`, `crsTypeOfFlow`, `crsTypeOfFinance`, and `crsCooperationModality`, and its name.                                                                            |
| `currency`, `price_basis`, `base_year`      | For an amount of money, the currency, such as `USD`, whether its prices are `current` or `constant`, and the base year of constant prices.                                                                                             |

A CSV without a bundle can be made smaller. [Choose the columns of a CSV](../build/api.md#choose-the-columns-of-a-csv) explains how.

## `data/codes.csv`

The label of every code in the data file, such as France for `country/FRA`. Its `code` column has the ids exactly as the data file writes them, so the two tables join on it. `datapackage.json` links the code columns to this file with a foreign key. The file is absent when the table has no codes.

## `SOURCES.md`

For every source, the file gives the publisher, a description, the page, the raw data link, the licence with its terms, how often the source updates, and the date of the DFO's last update. It also gives the text the publisher asks to be cited by, the steps the DFO applied to the data, and the history of those steps. A detail the source does not state is left out. The details are those the DFO had when it built the version. The source's page on [Sources](/data/sources) gives the current ones.

## `datapackage.json`

The descriptor follows the Data Package v2 profile. It lists one resource per data file, the sources, and a `dfo` property with the dataset's id and the call that rebuilds the version.

| Property                  | Content                                                                                                                                       |
| ------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------- |
| `$schema`                 | The Data Package v2 profile URL.                                                                                                              |
| `resources[]`             | One entry per data file: `name`, `path`, `mediatype`, `bytes`, `hash` (the file's SHA-256), an inline Table Schema, and the file's `sources`. |
| `resources[].profile`     | `tabular-data-resource`, written beside `type` so Data Package v1 readers, such as the R `frictionless` package, can open the bundle.         |
| `schema.foreignKeys`      | The links from code columns to `data/codes.csv`.                                                                                              |
| `licenses[]`, `sources[]` | The distinct sources, with their names and pages, and the distinct licences of those sources, with their names and terms pages.               |
| `contributors[]`          | The DFO as curator and contact, and the sources' publishers as creators.                                                                      |
| `dfo.spec`                | The dataset's `spec_id`. `definition.json` contains the full definition.                                                                      |
| `dfo.content_version`     | The `content_version` of the rows in the bundle.                                                                                              |
| `dfo.links`               | Links to this version, the dataset's versions, and the sources' documentation.                                                                |
| `dfo.reproducing_call`    | The API call that rebuilds the dataset: `method`, `url` and `options`. See below.                                                             |

## `definition.json` and `request.json`

`definition.json` is the dataset's definition: its indicators, places, and years. `request.json` is the request that rebuilds this version, with its method, path, and body.

## `CITATION.cff`

A [Citation File Format](https://citation-file-format.github.io/) (CFF) 1.2.0 file, written in YAML. CFF is a standard format for machine-readable citations. The DFO is the author of the extract. The sources appear as references with their publishers, links, and licences. The `notes` of a reference have the text the publisher asks to be cited by. To cite the data in a report, use a snapshot link in the form [Cite the DFO](cite.md) gives.

## Licences

`SOURCES.md` gives the sources' licences. A source's licence is also on its page on [Sources](/data/sources). The licence of the OECD Creditor Reporting System (CRS), for example, is the [OECD Terms and Conditions](https://www.oecd.org/en/about/terms-conditions.html).

## Get the data again

The bundle identifies a dataset and a version. Choose the request that matches your purpose.

- Download this bundle again with `GET /v/{cv}/data?format=bundle`. The README prints the `curl` command.
- Read the exact version with `GET /v2/datasets/{id}/versions/{cv}`. Its `files` field lists the available downloads.
- Request current data with `POST /v2/datasets/{id}/versions` and an empty JSON object.
- To ask for a rebuild of a particular version, use the same POST route with `{"rebuild":"<version id>"}`. `request.json` contains that request.

[Call the API directly](../build/api.md) shows how to follow a job. Compare the returned version and row digest with the ones you saved. [Versions and snapshots](versions.md) explains how to interpret a change.

## Next

- [Use a download in your code](../build/use-a-download-in-code.md) loads a downloaded file into pandas or R and keeps the citation with the results.
- [Versions and snapshots](versions.md) explains the `spec_id` and the `content_version` that the file name gives.
