---
description: Resolve a question, request a version, download its data, and cite the exact rows you used.
---

# Call the API directly

Use the DFO API at `https://developmentfinance.org/v2`. You can try it without a key. For repeated requests, see [Keys and limits](keys-and-limits.md). The [SDK quickstart](../start/quickstart.md) covers Python and TypeScript.

## Get a dataset

Run the following commands in one Bash session with `curl` and `jq` installed. They save the answer and version details alongside the download.

### 1. Check what the question means

```bash
export DFO_API=https://developmentfinance.org/v2

curl -fsS "$DFO_API/search/resolve" \
  -H 'Content-Type: application/json' \
  -d '{"question":"Aid from Germany to Kenya from 2018 to 2022"}' > answer.json

jq '.parts[] | {status, sentence, coverage, assumptions, warnings, dataset}' answer.json
```

A `definite` part names a dataset, which can cover less than you asked for. Before you use it, compare your question with what the answer says the dataset covers. In `sentence`, look for Germany as the provider, Kenya as the recipient, and a measure that matches what you mean by aid. `coverage.from` and `coverage.to` give the first and last year, which should be 2018 and 2022. `assumptions` lists choices search made for you, such as the unit. Read any `warnings` too. If anything is missing or different, reword the question. If a part offers `candidates`, refine the question to distinguish them. A question can have several parts. This example continues only for one definite part.

```bash
dataset=$(jq -er '
  .parts | select(length == 1) | .[0] |
  select(.status == "definite") | .dataset.id |
  select(test("^spec_[0-9a-f]{32}$"))
' answer.json) || exit 1
```

### 2. Request the latest version

`GET /v2/datasets/{id}` describes the dataset. Its `latest_version` can be null. To ask for current data, post an empty JSON object to the versions route. The API can return the version immediately or give you a job to follow.

```bash
curl -fsS "$DFO_API/datasets/$dataset/versions" \
  -H 'Content-Type: application/json' -d '{}' > result.json || exit 1

if jq -e 'has("done")' result.json >/dev/null; then
  job=$(jq -er '.id' result.json) || exit 1
  for attempt in {1..30}; do
    sleep 2
    curl -fsS "$DFO_API/jobs/$job" > result.json || exit 1
    jq -e '.done' result.json >/dev/null && break
  done
  version=$(jq -er 'select(.status == "succeeded") | .result.version' result.json) ||
    { jq '{status, problem}' result.json >&2; exit 1; }
else
  version=$(jq -er '.id' result.json) || exit 1
fi
```

If the job is still queued or running after the last poll, keep its id and check the same job later. If it failed, read `problem.code` before trying again.

### 3. Save the exact version and its citation

```bash
snapshot="$DFO_API/datasets/$dataset/versions/$version"
curl -fsS "$snapshot" > version.json || exit 1
jq '{id, dataset, cite_as, cite_text, citation, retention, expires_at, files}' version.json
```

Keep `dataset`, `version`, and the URL in `cite_as`. The first two let you fetch the same version later. Use the URL in your citation. `citation` lists the sources with their licences. An entry has an `attribution` text where the publisher asks to be cited in set words.

A `temporary` version is removed after the date and time in `expires_at`, given in UTC, and its citation URL then stops returning the data. A signed-in user can [make the version permanent](../data/updates-and-revisions.md#make-a-version-permanent) with an API key before that date. [Versions and snapshots](../data/versions.md) explains what happens when the source changes.

### 4. Download the file

When the version offers a bundle, save it with its README and citation. Otherwise, check for a CSV and keep the version details alongside it.

```bash
if jq -e '.files.bundle' version.json >/dev/null; then
  curl -fsSL --retry 5 --retry-max-time 120 "$snapshot/data?format=bundle" -o bundle.zip
else
  jq -e '.files.csv' version.json >/dev/null || exit 1
  curl -fsSL --retry 5 --retry-max-time 120 "$snapshot/data?format=csv" -o data.csv
fi
```

The file request can redirect to storage. Follow the redirect without forwarding credentials to a different host. For a CSV, use `format=csv`. For a page of rows, use `format=json`. An entry of `files` with the `state` `pending` is a file the DFO has not written yet. Its download answers `503` with the code `service_unavailable` and the cause `file_pending`. Wait for the number of seconds in `Retry-After` and repeat the same download, as `--retry` does.

## Choose the columns of a CSV

Name the columns to keep in `columns`, separated by commas. This request keeps the names of the provider, recipient, and unit, and leaves out the other labels and the codes:

```bash
curl -fsSL "$snapshot/data?format=csv&columns=financingProvider_label,financingRecipient_label,unit_label" -o data.csv
```

You can leave out labels, codes, code systems, party classes, and the amounts behind a share. The file always keeps every other column, such as the value, unit, currency, prices, year, and source, because a figure cannot be read correctly without them. A name the file does not have is refused with `request_invalid`, and the message lists the columns.

Excel, JSON, Parquet, and the bundle always have every column. Cite the version, since a CSV with chosen columns has no id.

## Handle errors

Use the HTTP status and the JSON body's `code` to decide what to do. To read a problem with curl, omit `-f` or use `--fail-with-body`.

| Code                | What to do                                                                           |
| ------------------- | ------------------------------------------------------------------------------------ |
| `version_unknown`   | Check that the version belongs to the dataset in the URL.                            |
| `version_expired`   | Request current data if a newer version is acceptable.                               |
| `version_replaced`  | Check the successor in `next` before using it. Keep the original id in your records. |
| `version_withdrawn` | Stop using this version.                                                             |
| `rate_limited`      | Wait for the interval in `Retry-After`.                                              |

## Explore the API

`GET /v2` lists the service's limits and formats. `GET /v2/openapi.json` describes the requests and responses. Use the [graph](../data/ontology.md) to look up an indicator or place and [the bundle guide](../data/bundle.md) to read a download.
