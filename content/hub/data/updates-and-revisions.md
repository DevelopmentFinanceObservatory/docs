---
description: How current DFO figures are, what happens when a source revises a figure, and how long the DFO keeps each version and file.
---

# Updates and revisions

A live figure on the DFO updates when the DFO loads a publisher's revision. A snapshot keeps the figure it recorded. Cite a snapshot when the figure must stay fixed, and use a live link when it should stay current.

## How current a figure is

Publishers set their own release schedules. Each source's page on [Sources](/data/sources) lists how often it updates, when it was last refreshed and by whom, and when the next refresh is due.

For sources the DFO imports itself, pipelines check daily for new releases. Each new release is downloaded, checked, and loaded into the DFO's knowledge graph. If a release fails a check, the graph keeps the previous release. Series from the base Data Commons and the UN System Data Commons update on each Commons' schedule.

The graph stores the latest release of each source. Earlier values survive only in snapshots, stored versions, and saved files.

For 15 minutes after confirming a dataset, the DFO serves it without rechecking its sources. After that, the next request starts a check of the dataset against its sources' refresh dates, and the DFO rebuilds the dataset if any date has changed. A rebuild that produces different rows assigns a new version id (`content_version`). If the rows stay the same, the version id stays the same.

An API response for current data carries `x-dfo-freshness`. The value is `current` when the DFO confirmed the dataset within the last 15 minutes, `pending` while a check runs, and `stale` when no check could run. In all three cases, the response returns the last confirmed dataset.

## What a revision does to your figure

What you see after a source revises a figure depends on your link:

- A live link on [/data](/data) reruns the question and shows the new figures.
- A live Studio link redraws each data card on current data. Titles, notes, and text cards stay as written.
- An embed updates if its link is live and stays fixed if its link is a snapshot.
- A snapshot link, on /data or in Studio, shows the rows it captured regardless of later source revisions.

A Studio conversation link is always a snapshot. In Studio, **Make this link a snapshot** turns a live link into a snapshot at the same URL. The change is permanent.

## How long the DFO keeps a version

The DFO keeps a snapshot link's data until its owner deletes the link. Creating a snapshot link pins its data, and the DFO creates the link only if the pin succeeds. If the DFO takes a version down, it records the takedown. An API request for that version then returns `410` with the code `snapshot_revoked`.

Files and versions fetched through the API, an AI assistant connected to the DFO, or the SDK are kept according to whether they are pinned:

- An unpinned file stays in the working store for at least 30 days after it is created, and the stored rows it was made from stay for at least 30 days after they were stored.
- A saved download link continues to work after 30 days while the DFO holds the file or its stored rows. Fetching the link regenerates the file from the stored rows if needed and renews both for another 30 days. After 30 days, the DFO can delete the file and rows at any time.
- The DFO keeps a pinned version indefinitely. Any caller, with or without an API key, can pin a version with `POST /api/v1/datasets/{spec_id}/{content_version}/pin`, and the response's `pinned.url` is the link to cite. [Call the HTTP API directly](../build/http-api.md) shows the request and the daily allowance.
- A download from /data pins its version, so the version link in the bundle lasts indefinitely. If that pin fails, the download completes anyway and the DFO keeps the version for at least 30 days. The version's page on /data shows either "Kept indefinitely" or "Kept until" followed by a date.

Each dataset response reports its retention as either `{"pinned": true}` or `{"pinned": false, "held_until": "2027-01-02T21:11:33Z"}`, where `held_until` marks the end of the stored rows' 30-day floor. Once both the file and its stored rows are gone, requesting that version returns `410` with the code `artifact_expired`. Requests to the dataset's `spec_id` continue to return the current figures.

## Check whether a figure changed

Open the live link beside the snapshot you cited, or fetch the dataset again and compare version ids. Matching `content_version` values mean identical rows. The Python SDK can fetch the latest version and compare it against a saved file:

```python
old = dfo.load("kenya-debt.parquet")
new = dfo.fetch(old.ref, latest=True)
if new.ref != old.ref:
    print("DFO's data has changed since you saved it")
```
