---
description: Load a CSV download from /data into pandas or R and keep its citation with your results.
---

# Use a download in your code

To get DFO data straight into Python or TypeScript, use the [SDK](../start/quickstart.md). This page is for a file you have already downloaded from /data. It shows how to open the file in Python or R and work with the numbers. The example uses aid for health in Nigeria. It keeps only official development assistance, totals it by year, and saves the result with the download's citation (`CITATION.cff`). If you don't write code, you can open the CSV download in Excel instead, or use DFO Studio to make charts without any code.

## Example output

A download from [`/data`](/data) contains a README, the data file, a table of code names, `SOURCES.md`, `CITATION.cff`, and `datapackage.json`. For the Nigeria health download, the pandas script prints official development assistance (ODA) gross disbursements in millions of current US dollars.

```text
time_period
2021    1242.3
2022    1538.6
2023    1257.1
2024    1400.5
2025    1046.7
Name: value, dtype: float64
```

## Before you start

- Python with `pandas`, or R with `readr` and `dplyr`.
- A download. On `/data`, search for "CRS disbursements to Nigeria for health". Select the arrow beside the download button to open **Download options**. Choose **CSV** under **Format**, and leave **README** and **Sources & Citations** ticked. Select **Download CSV**. [Use the website](../start/use-the-website.md#downloads) lists what the zip contains.

The file name is the `content_version`, the id of the exact rows in the file. Your numbers match this page when your file is `cv_07ec7e661313959016fb517b343c3f42.zip`. A different name means the rows changed, because the publisher revised the source or the DFO changed its processing. [The data bundle](../data/bundle.md#file-names) lists the names of the other files.

## Steps

1. Unzip the download into a folder.

   ```console
   $ unzip cv_07ec7e661313959016fb517b343c3f42.zip -d nga-health
    inflating: nga-health/data/oecd-creditor-reporting-system.csv
    inflating: nga-health/CITATION.cff
    inflating: nga-health/README.md
    inflating: nga-health/SOURCES.md
    inflating: nga-health/data/codes.csv
    inflating: nga-health/datapackage.json
    inflating: nga-health/definition.json
    inflating: nga-health/request.json
   ```

1. Load the data, then sum ODA by year. A search can return several flow types, and their sum mixes aid with other finance. The script keeps only ODA rows before it sums them. Run the script from the folder containing `nga-health`. The script prints the output above.

   ```python
   import shutil
   from pathlib import Path

   import pandas as pd

   bundle = Path("nga-health")
   df = pd.read_csv(
       bundle / "data" / "oecd-creditor-reporting-system.csv", dtype={"time_period": str}
   )

   oda = df[df["stat_var"].str.contains("CRSTypeOfFlow10_")]
   by_year = oda.groupby("time_period")["value"].sum().div(1e6).round(1)
   print(by_year.tail(5))

   by_year.to_csv("nga-health-oda.csv")
   shutil.copy(bundle / "CITATION.cff", "nga-health-oda.CITATION.cff")
   ```

   A row in this CRS download is one provider, one year, and one indicator. `value` uses the currency in `unit`, here `CurrencyUSD`. The indicator's id in `stat_var` contains the row's CRS codes: `CRSTypeOfFlow…` for type of flow, `CRSTypeOfFinance…` for type of finance, `CRSCooperationModality…` for modality, and `CRSPurposeCode…` for purpose. `stat_var_label` gives them in words. `CRSTypeOfFlow10` is official development assistance. The script reads `time_period` as text by setting `dtype`. If pandas reads it as an integer, `df["time_period"] == "2024"` does not return any rows. `data/codes.csv` gives the plain names of the codes, such as Kenya for `country/KEN`. `SOURCES.md` gives the sources' licences.

1. Keep the citation with your results. The script in step 2 copies `CITATION.cff` next to `nga-health-oda.csv`. To cite the data in a report, use a snapshot link in the form that [Cite the DFO](../data/cite.md) gives.

### Load it in R

<!-- TODO: verify. This R code has not been run; no R installation was available when it was written. -->

```r
library(readr)
library(dplyr)

df <- read_csv(
  "nga-health/data/oecd-creditor-reporting-system.csv",
  col_types = cols(time_period = "c")
)

df |>
  filter(grepl("CRSTypeOfFlow10_", stat_var)) |>
  group_by(time_period) |>
  summarise(value_musd = round(sum(value) / 1e6, 1)) |>
  tail(5)

file.copy("nga-health/CITATION.cff", "nga-health-oda.CITATION.cff")
```

## Verify it worked

The script creates `nga-health-oda.csv` and `nga-health-oda.CITATION.cff` in the folder where you run it. For the download named above, the 2024 row of `nga-health-oda.csv` reads `2024,1400.5`.

## Troubleshooting

- `FileNotFoundError` on `nga-health/data/oecd-creditor-reporting-system.csv`. Run the script from the folder containing `nga-health`.

!!! note
    The sources' licences and attribution texts are in `SOURCES.md` and on the [Sources](/data/sources) pages.

## Next

- [The data bundle](../data/bundle.md) lists every file in the download and every field in `datapackage.json`, and explains how to get the same dataset again without a key.
- The [SDK quickstart](../start/quickstart.md) fetches data from Python or TypeScript with no download.
