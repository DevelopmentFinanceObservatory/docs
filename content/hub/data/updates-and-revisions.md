---
description: How current DFO data is, what happens when a source revises a number, and how long the DFO keeps versions and files.
---

# Updates and revisions

A live link shows new numbers when the DFO loads a publisher's revision. A snapshot keeps the numbers it recorded. Cite a snapshot when the numbers must stay fixed, and use a live link when they should stay current.

## How current the data is

Publishers release on different schedules. A source's page on [Sources](/data/sources) lists how often it updates, when it was last refreshed and by whom, and when the next refresh is due.

For sources the DFO imports itself, pipelines check daily for new releases. The pipelines download new releases, check them, and load them into the knowledge graph. If a release fails a check, the graph keeps the previous release. Indicators from the base Data Commons and the UN System Data Commons update on those Commons' schedules.

The graph stores the latest release of every source. Earlier numbers remain only in snapshots, stored versions, and saved files.

The DFO rebuilds a dataset when a rebuild is due and someone asks for its latest version. Once a day, it also rebuilds the due datasets that live cards and live shares read. When a rebuild is due depends on the sources:

- For sources the DFO imports, a rebuild is due after the DFO loads a new release of one of them, and at the latest 7 days after the last build.
- For indicators from the base Data Commons or the UN System Data Commons, a rebuild is due 24 hours after the last build.

A rebuild that produces different rows gets a new `content_version`. If the rows are the same, so is the `content_version`.

`GET /v2/datasets/{id}` states how current a dataset is. `checked_at` is when the DFO began the build that last confirmed the latest version. For a calculation, which can reuse data read earlier, `latest_version.data_built_at` gives the age of the data. `latest_version.stale` is `true` when a rebuild is due, and a request for the latest version usually starts one.

If a source is down at that moment and only newer data are due, the DFO returns the version it already has, with the warning `not_refreshed`. It asks the source again after 15 minutes, and `stale` stays `true` until a rebuild succeeds. Don't poll until `stale` is `false`: use the version you have, and ask again later.

## What a revision does to your numbers

What you see after a source revises a number depends on your link:

- A live link on [/data](/data) fetches current data and shows the new numbers.
- A live Studio link redraws its data cards on current data. Titles, notes, and text cards stay as written.
- An embed updates if its link is live and stays fixed if its link is a snapshot.
- A snapshot link, on /data or in Studio, shows the rows it captured regardless of later source revisions.

A Chat + Canvas link is always a snapshot. A Studio canvas or card link is live or a snapshot, as its owner chose. In Studio, **Make this link a snapshot** turns a live link into a snapshot at the same URL. The change is permanent.

## How long the DFO keeps a version

Check `retention` in the response to `GET /v2/datasets/{id}/versions/{cv}`.

| Value       | How long the version stays available                              |
| ----------- | ----------------------------------------------------------------- |
| `temporary` | Until the date and time in `expires_at`. The DFO then removes it. |
| `kept`      | While a component uses it or the DFO reserves it.                 |
| `permanent` | The version has no expiry date.                                   |

Only a temporary version has `expires_at`. It is in UTC, so `2027-01-26T09:30:00Z` (an example) means 09:30 UTC on 26 January 2027. The SDKs call a permanent version pinned.

A takedown can still prevent access. A request for an unavailable version returns HTTP 410. Check the code before deciding what to do. `version_expired` means the version has expired. `version_withdrawn` means the DFO has withdrawn it. For `version_replaced`, check the link in `next` and review what changed before updating your citation.

### Make a version permanent

A signed-in user makes a version permanent by creating a citation of it, using an [API key](../build/keys-and-limits.md). The citation is a published component, and the version stays permanent even if you delete the component. You can create 50 citations a day (UTC).

With the `version.json` that [Call the API directly](../build/api.md) saves, and your key in `DFO_API_KEY`, run:

```bash
dataset=$(jq -er '.dataset.id' version.json) || exit 1
version=$(jq -er '.id' version.json) || exit 1

jq -n --arg dataset "$dataset" --arg version "$version" \
  '{kind: "citation", source: {dataset: $dataset, version: $version}}' |
  curl -fsS "https://developmentfinance.org/v2/components" \
    -H "Authorization: Bearer $DFO_API_KEY" \
    -H "Idempotency-Key: $(uuidgen)" \
    -H 'Content-Type: application/json' \
    -d @- || exit 1

curl -fsS "https://developmentfinance.org/v2/datasets/$dataset/versions/$version" | jq '.retention'
```

The last command prints `"permanent"`.

## Check whether a number changed

Open the live link beside the snapshot you cited, or fetch the dataset again and compare `content_version` values. Matching values mean identical rows. The Python SDK can fetch the latest version and compare it against a saved file:

```python
old = dfo.load("kenya-debt.parquet")
new = dfo.fetch(old.ref, latest=True)
if new.ref != old.ref:
    print("DFO's data has changed since you saved it")
```
