---
description: What spec_id and content_version identify, how a live request differs from a snapshot, and which ids reproduce the exact rows in code.
---

# Versions and snapshots

An indicator (a statistical variable) defines one kind of number, and a dcid identifies a graph node. [The ontology and the knowledge graph](ontology.md) explains both.

To reproduce a result, keep the dataset id, the version id, and the citation URL. To check for updates, ask for a new version of the same dataset.

## The spec and its `spec_id`

A spec describes the data request. For example, it can select grants from France to Togo for basic health care. A dataset id starts with `spec_`. A change to the requested places, years, or measure can give you a different dataset id. The publisher can add observations without changing the request.

A definite search result gives you this id in `parts[].dataset.id`. Check the part's sentence before using it. `GET /v2/datasets/{id}` returns the definition and the latest version the DFO knows about. The `latest_version` field is null if the dataset has no current version.

## The `content_version`

A version id starts with `cv_`. It identifies one result of the request. A dataset can have many versions. You can download the same version in several formats. The formats have different file digests.

The version's `rows_sha256` lets you compare the rows independently of the file format. For a calculation, its `inputs` identify the versions it used. Keep the version id even if the rows match another version.

## Live requests and snapshots

| To do this                      | Send this request                                     |
| ------------------------------- | ----------------------------------------------------- |
| Check the last recorded version | `GET /v2/datasets/{id}`                               |
| Request current data            | `POST /v2/datasets/{id}/versions` with `{}`           |
| List versions, newest first     | `GET /v2/datasets/{id}/versions`                      |
| Read an exact version           | `GET /v2/datasets/{id}/versions/{cv}`                 |
| Download its rows as CSV        | `GET /v2/datasets/{id}/versions/{cv}/data?format=csv` |

A request for current data may start a job. Follow the job until it succeeds or fails. An exact read stays on the version you named. If the DFO has replaced that version, check the successor before using it. [Updates and revisions](updates-and-revisions.md) explains how long the DFO keeps a version and how to make one permanent.

## Where the ids appear

In a version response, `dataset.id` names the request and `id` names the version. In a downloaded [bundle](bundle.md), check the README and `datapackage.json`. Use the version's `cite_as` URL in your report.

## Reproduce the exact rows in code

[Call the API directly](../build/api.md) saves the answer to `answer.json` and the version to `version.json`. Run the following in the same directory to fetch a page of the original rows.

```bash
dataset=$(jq -er '.dataset.id' version.json) || exit 1
version=$(jq -er '.id' version.json) || exit 1
curl -fsS "https://developmentfinance.org/v2/datasets/$dataset/versions/$version/data?format=json"
```

For the complete dataset, use one of the files listed in `version.json`. Keep a local copy with your analysis if you need it after the version expires.

## Next

- [The data bundle](bundle.md) lists what a download contains, including the call that reproduces it.
- [Use the website](../start/use-the-website.md#share-a-result) shows how to pick between the two kinds of links on `/data`.
