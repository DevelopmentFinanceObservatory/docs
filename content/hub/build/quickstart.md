---
description: Ask the DFO a question from Python or TypeScript, check what it understood, get the table, and fetch that exact version again later.
---

# SDK quickstart

The Python and TypeScript clients for the Development Finance Observatory (DFO) turn a plain-language question into a versioned table. You need no account or API key.

## Install

:::tabs

::tab{label="Python"}

`development-finance` imports as `dfo` and needs Python 3.12 or later. The `pandas` extra adds `to_pandas()`.

```bash
uv add "development-finance[pandas]"        # in a uv project
pip install "development-finance[pandas]"   # with pip
```

::tab{label="TypeScript"}

`@developmentfinance/client` is ESM-only and supports both browsers and Node 22.18 or later. The saving and loading steps below need Node.

```bash
npm install @developmentfinance/client
```

:::

## Ask a question

Search interprets your question and returns a reading that names the measure, the places, the years, the unit, and the source. Only the reading comes back at this step, so you can check it before downloading rows.

:::tabs

::tab{label="Python"}

```python
import dfo

answer = dfo.search("ODA from Germany to Nigeria")
print(answer)
```

::tab{label="TypeScript"}

```ts
import { Client } from "@developmentfinance/client";

const client = new Client();
const answer = await client.search("ODA from Germany to Nigeria");
console.log(String(answer));
```

:::

```text
Germany's net disbursements (bilateral flows) to Nigeria for official development assistance, 1960 to 2024. Current US dollars · OECD DAC2a.
  Fetch: answer.fetch()
```

Check the reading before you fetch. Search is model-driven, so the reading can differ from what you meant. Here, "ODA" became net bilateral disbursements in current US dollars. If the reading is wrong, reword the question (for example, "gross ODA disbursements from Germany to Nigeria in constant prices"). When a question has several readings, the answer lists them numbered from 0. Call `answer.choose(0)` (`await answer.choose(0)` in TypeScript) to get a new answer for the first reading.

## Fetch and save the table

`answer.fetch()` builds the table on the DFO's servers and downloads it.

:::tabs

::tab{label="Python"}

```python
data = answer.fetch()
print(data)

df = data.to_pandas()
print(df.iloc[:, :4].tail(3))

data.save("german-oda.parquet")
```

```text
<Dataset Germany's net disbursements (bilateral flows) to Nigeria for official development assistance, 1960 to 2024. Current US dollars · OECD DAC2a.
  Source: OECD DAC2A
  Version: cv_b8706e8a1459d68a2b78114986e03b83 (exact), held until 16 December 2026, not pinned
  Rows: 65, time_period as integer years
  Keep: data.save(path) · newest later: dfo.fetch(data.ref, latest=True)>
    time_period financingProvider_label financingRecipient_label        value
62         2022                 Germany                  Nigeria  106367247.0
63         2023                 Germany                  Nigeria  118463280.0
64         2024                 Germany                  Nigeria   75121452.0
```

::tab{label="TypeScript"}

```ts
const data = await answer.fetch();
console.log(String(data));

const rows = await data.toRows();
console.log(rows.at(-1));

await data.save("german-oda.parquet");
```

```text
<Dataset Germany's net disbursements (bilateral flows) to Nigeria for official development assistance, 1960 to 2024. Current US dollars · OECD DAC2a.
  Source: OECD DAC2A
  Version: cv_b8706e8a1459d68a2b78114986e03b83 (exact), held until 16 December 2026, not pinned
  Rows: 65, time_period as integer years
  Keep: JSON.stringify(data.ref) · newest later: client.fetch(data.ref, { latest: true })>
{
  time_period: 2024,
  financingProvider_label: 'Germany',
  financingRecipient_label: 'Nigeria',
  value: 75121452,
  unit_label: 'Current US dollars',
  ...
}
```

:::

`data.save()` writes the rows, the citation, and the version reference to one Parquet file.

Your output will differ. The DFO picks up new releases from each source, so the version id, the years, and the values change over time. The `cv_` id is the content version. It names this exact set of rows.

## Check whether the data changed

`data.ref` identifies the exact version you fetched. Pass it to `fetch()` with `latest` set and compare the returned reference with the saved one. The two references stay equal while the DFO serves the same rows.

:::tabs

::tab{label="Python"}

```python
import dfo

old = dfo.load("german-oda.parquet")
new = dfo.fetch(old.ref, latest=True)
if new.ref != old.ref:
    print("The DFO's data has changed since you saved it")
    new.save("german-oda.parquet")
```

`dfo.fetch(old.ref)` without `latest` returns the saved version's rows again, until the "held until" date printed on the dataset.

::tab{label="TypeScript"}

```ts
import { Client, load } from "@developmentfinance/client";

const client = new Client();
const old = await load("german-oda.parquet");

const newest = await client.fetch(old.ref, { latest: true });
if (!newest.ref.equals(old.ref)) {
  console.log("The DFO's data has changed since you saved it");
  await newest.save("german-oda.parquet");
}
```

`client.fetch(old.ref)` without `latest` returns the saved version's rows again, until the "held until" date printed on the dataset.

:::

## Next

- Get a free API key in [Keys and limits](keys-and-limits.md). A script without a key gets 20 API calls a minute for its network address, and a key gives your account 600.
- Read the [Python](https://github.com/DevelopmentFinanceObservatory/sdk/blob/main/python/README.md) and [TypeScript](https://github.com/DevelopmentFinanceObservatory/sdk/blob/main/typescript/README.md) SDK guides for multiple readings, narrowing a fetch, computing a figure on the DFO, cards and shares, and pipelines.
- [Call the HTTP API directly](http-api.md) from any other language.
- Read [Updates and revisions](../data/updates-and-revisions.md) for how long the DFO keeps a version and what a pinned version is.
