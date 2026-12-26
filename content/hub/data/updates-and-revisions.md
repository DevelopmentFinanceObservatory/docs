---
description: How current DFO data is, what happens when a source revises a number, and how long the DFO keeps versions and files.
---

# Updates and revisions

A live link shows new numbers when the DFO loads a publisher's revision. A snapshot keeps the numbers it recorded. Cite a snapshot when the numbers must stay fixed, and use a live link when they should stay current.

## How current the data is

Publishers release on different schedules. A source's page on [Sources](/data/sources) lists how often it updates, when it was last refreshed and by whom, and when the next refresh is due.

For sources the DFO imports itself, pipelines check daily for new releases. The pipelines download new releases, check them, and load them into the knowledge graph. If a release fails a check, the graph keeps the previous release. Indicators from the base Data Commons and the UN System Data Commons update on those Commons' schedules.

The graph stores the latest release of every source. Earlier numbers remain only in snapshots, stored versions, and saved files.

For 15 minutes after confirming a dataset, the DFO serves it without rechecking its sources. After that, at the next request the DFO checks the dataset against its sources' refresh dates. If any date has changed, it rebuilds the dataset. A rebuild that produces different rows gets a new `content_version`. If the rows are the same, so is the `content_version`.

An API response for current data includes the header `x-dfo-freshness`. The value is `current` when the DFO confirmed the dataset within the last 15 minutes, `pending` while a check runs, and `stale` when no check could run. In all three cases, the response returns the last confirmed dataset.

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
| `temporary` | Until the time in `expires_at`. Save a copy if you need it later. |
| `kept`      | While a component uses it or the DFO reserves it.                 |
| `permanent` | The version has no expiry date.                                   |

A takedown can still prevent access. A request for an unavailable version returns HTTP 410. Check the code before deciding what to do. `version_expired` means the version has expired. `version_withdrawn` means the DFO has withdrawn it. For `version_replaced`, check the link in `next` and review what changed before updating your citation.

## Check whether a number changed

Open the live link beside the snapshot you cited, or fetch the dataset again and compare `content_version` values. Matching values mean identical rows. The Python SDK can fetch the latest version and compare it against a saved file:

```python
old = dfo.load("kenya-debt.parquet")
new = dfo.fetch(old.ref, latest=True)
if new.ref != old.ref:
    print("DFO's data has changed since you saved it")
```
