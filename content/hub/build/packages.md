---
description: Client libraries for the DFO API and open-source Python packages from the same team for development-finance data.
---

# Packages

The DFO publishes two client libraries for its API, and the same team maintains open-source Python packages for development-finance data. Use a client library to get DFO data in code. Use a Python package to work with a source's own published files, convert prices, or repeat a step the DFO runs.

## Client libraries

| Package                                          | Install                                  | What it does                                                                                                                                 |
| ------------------------------------------------ | ---------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------- |
| `development-finance` (Python, imports as `dfo`) | `pip install development-finance`        | Asks the DFO a question, fetches a versioned table, computes figures on the DFO, and publishes cards and shares. Needs Python 3.12 or later. |
| `@developmentfinance/client` (TypeScript)        | `npm install @developmentfinance/client` | The same calls with TypeScript naming, for Node 22.18 or later and browsers.                                                                 |

See the [SDK quickstart](quickstart.md) for examples and the [SDK repository](https://github.com/DevelopmentFinanceObservatory/sdk) for guides and changelogs.

## Python packages

| Package                                                     | What it does                                                                                                                      | How the DFO uses it                                                                                                   |
| ----------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------- |
| [oda-reader](../../oda_reader/index.md)                     | Downloads seven development-finance datasets, six from the OECD (including DAC1, DAC2a, DAC2b, and the CRS) and one from AidData. | Imports DAC1, DAC2a, DAC2b, and the CRS.                                                                              |
| [imf-reader](../../imf-reader/index.md)                     | Reads the IMF's World Economic Outlook and Special Drawing Rights rates into pandas.                                              | Imports the World Economic Outlook.                                                                                   |
| [dcp-tools](../../dcp-tools/index.md)                       | Builds files for a Data Commons Platform instance, uploads them, and starts ingestion.                                            | Loads the DFO's data and ontology into its knowledge graph.                                                           |
| [oda-data](https://github.com/ONEcampaign/oda_data_package) | Builds ODA indicators from OECD DAC data, including multilateral spending imputed to donors and sectors.                          | Builds ONE's imputed multilateral sectors dataset.                                                                    |
| [ResolveKit](https://jm-rivera.github.io/resolvekit/)       | Matches messy names and codes for places and entities to canonical entities.                                                      | Resolves places and organisations named in a search question, or sent to the graph's resolve operation, to graph ids. |
| [pydeflate](https://jm-rivera.github.io/pydeflate/)         | Converts figures between current and constant prices, and between currencies.                                                     | None. The DFO converts prices with its own tables.                                                                    |
| [tossd-reader](../../tossd-reader/index.md)                 | Loads TOSSD (Total Official Support for Sustainable Development) activity records into pandas.                                    | None. The DFO does not serve TOSSD data.                                                                              |

Every package needs Python 3.12 or later (`dcp-tools` needs 3.13 or later). All but `tossd-reader` install from PyPI under the names above. `tossd-reader` installs from GitHub.

```bash
pip install git+https://github.com/ONEcampaign/tossd-reader.git
```
