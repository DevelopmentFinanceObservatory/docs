---
description: What spec_id and content_version identify, how a live request differs from a snapshot, and which ids reproduce the exact rows in code.
---

# Versions and snapshots

An indicator (a statistical variable) defines one kind of number, and a dcid identifies a graph node. [The ontology and the knowledge graph](ontology.md) explains both.

Every DFO dataset has two ids. The `spec_id` identifies the spec, the data request. The `content_version` identifies one version, the exact rows the spec returned at one time. Share links, downloads, and analysis tools use both. The examples on this page use the dataset for France's basic health care grants to Togo:

```
spec_19e75bf0f03c57ec5445816962ae3896   ODA standard grants for basic health care, France to Togo
cv_bb41020eae566cb1de761425ac5cd493     the rows it returns until the data behind them changes
```

The `content_version` changes when the rows change, so a later fetch can return a different one.

## The spec and its `spec_id`

A spec is the DFO's exact interpretation of a data request, written as graph references. It describes which observations to fetch and does not contain data. The spec above has this identity in a Search response:

```json
{
  "identity_version": "spec1",
  "shape": {
    "kind": "statvar_schema",
    "population_type": "FinancialFlow",
    "measured_property": "amount",
    "stat_type": "measuredValue",
    "measurement_qualifier": "Nominal"
  },
  "slots": [
    {"property": "crsCooperationModality", "binding": {"state": "unbound"}},
    {"property": "crsPurpose", "binding": {"state": "value", "ref": "CRSPurposeCode12220"}},
    {"property": "crsTypeOfFinance", "binding": {"state": "value", "ref": "CRSTypeOfFinance110"}},
    {"property": "crsTypeOfFlow", "binding": {"state": "value", "ref": "CRSTypeOfFlow10"}},
    {"property": "financialFlowType", "binding": {"state": "value", "ref": "Disbursement"}},
    {"property": "nettingBasis", "binding": {"state": "value", "ref": "Gross"}}
  ],
  "entities": {"destination": ["country/TGO"], "origin": ["country/FRA"]},
  "requested_window": {"kind": "all"}
}
```

The `spec_id` is `spec_` followed by the first 32 hex characters of a SHA-256 over the canonical form of that identity. Canonical means aliases resolved to graph references, strings normalised, sets sorted, and the result serialised with JSON Canonicalization (RFC 8785). Two requests share a `spec_id` only when they resolve to the same canonical form, however they are worded. A request for grants binds finance type to `CRSTypeOfFinance100`, the code for grants in general, and a request for standard grants binds it to `CRSTypeOfFinance110`, so their ids differ:

```
{"spec_id":"spec_19e75bf0f03c57ec5445816962ae3896","finance":"CRSTypeOfFinance110"}
{"spec_id":"spec_49b9c86d57db2e6b708c2187ddfb4307","finance":"CRSTypeOfFinance100"}
```

```bash
DFO_API=https://developmentfinance.org
for q in "ODA standard grants for basic health care from France to Togo" \
         "ODA grants for basic health care from France to Togo"; do
  curl -s -X POST "$DFO_API/api/v1/search/resolve" \
    -H 'Content-Type: application/json' \
    -d "{\"input\":{\"kind\":\"raw_text\",\"query\":\"$q\"}}" |
    jq -c '.parts[0].spec | {spec_id, finance: (.definition.identity.slots[] | select(.property=="crsTypeOfFinance") | .binding.ref)}'
done
```

The hash leaves out the indicators the spec resolves to, the years with data, and the facet the platform selects. The id therefore stays the same when a source adds a year or the graph gains an indicator. A facet is the provenance, unit, and measurement method of an observation, as [The ontology and the knowledge graph](ontology.md#facets) explains. Here `requested_window` is `all`, so the same `spec_id` covers the new years the OECD Creditor Reporting System (CRS) publishes.

Searching computes a `spec_id` and stores nothing. The first download, share link, or explicit registration saves the spec in the registry, where anyone can fetch it by `spec_id`.

## The `content_version`

A `content_version` is `cv_` followed by 32 hex characters. It is a digest of the materialised rows: their indicators, roles, periods, values, and units, and the measurement methods and provenances of their facets. Fetching the spec again returns the same `content_version` whenever the rows are identical, even if the graph, a source, a rate table, or the DFO's software changed in between. When the OECD revises a number, or a processing change alters a row, the next fetch returns a new one.

A snapshot keeps the lineage of the run that first produced its rows: the graph and source revisions it read and any conversion inputs. A later run that yields the same rows returns the same `content_version` and leaves that record as it was.

One `spec_id` has many `content_version`s over time. The DFO can render one `content_version` as CSV, Excel, Parquet, or a zipped [bundle](bundle.md). The formats are separate files, and every file has an `artifact_digest` (`sha256:` and 64 hex characters).

<!-- TODO: the dev deployment reports graph_revision as "unavailable:dfo-dcp-revision-endpoint-absent" with a revision_unavailable warning in every manifest. Describe graph_revision here once the revision endpoint exists. -->

## Live requests and snapshots

A live request uses the `spec_id` alone. Fetching it re-runs the spec against the live graph and can return newer rows. Fetching this one returns:

```json
{
  "content_version": "cv_bb41020eae566cb1de761425ac5cd493",
  "window": {
    "kind": "all",
    "origin": "default",
    "end_year": 2024,
    "start_year": 2003
  }
}
```

```bash
curl -s "$DFO_API/api/v1/datasets/spec_19e75bf0f03c57ec5445816962ae3896" |
  jq '{content_version, window: .coverage.window}'
```

A snapshot is the `spec_id` with a `content_version`. Fetching it returns the stored record and files exactly as they were first made, without querying the graph. Keep the `content_version` from an earlier fetch or download, and fetch the snapshot with it later. The snapshot for this dataset returns:

```json
{
  "spec_id": "spec_19e75bf0f03c57ec5445816962ae3896",
  "content_version": "cv_bb41020eae566cb1de761425ac5cd493",
  "rows": 33,
  "artifacts": [
    {
      "artifact_digest": "sha256:bf9d2f707dcee31f8ac5040666f1041c53968446bd099d1ab738af936419f57a",
      "tier": "working",
      "url": "/api/datasets/spec_19e75bf0f03c57ec5445816962ae3896/cv_bb41020eae566cb1de761425ac5cd493/files/sha256:bf9d2f707dcee31f8ac5040666f1041c53968446bd099d1ab738af936419f57a"
    },
    …
  ]
}
```

```bash
CV=$(curl -s "$DFO_API/api/v1/datasets/spec_19e75bf0f03c57ec5445816962ae3896" | jq -r .content_version)
curl -s "$DFO_API/api/v1/datasets/spec_19e75bf0f03c57ec5445816962ae3896/$CV" |
  jq '{spec_id: .definition.spec_id, content_version, rows: .coverage.rows, artifacts: [.artifacts[] | {artifact_digest, tier, url}]}'
```

A file in `artifacts` has a `url`, a download link that works while the DFO stores the rows. It is a path on the API host. A `GET` on it returns `302` and redirects to the file at a signed storage URL that is valid for 5 minutes. Fetch the link when you want the file, and follow the redirect.

The DFO stores snapshot files in one of two tiers. The working tier keeps a file for at least 30 days after the DFO stores it. A download in the first 23 days leaves that date unchanged. A download link fetched in the last 7 days, or after the 30 days, renews its file for another 30 days while the DFO stores the file or the rows it came from. Once both are gone, the snapshot returns `410` with code `artifact_expired` and the `spec_id` route. Pinning copies a file to the pinned tier, where it never expires. Any caller can pin a version through `POST /api/v1/datasets/{spec_id}/{content_version}/pin`, within a daily limit.

## Where the ids appear

- Share links on `/data` are short `/s/…` links. A live link stores the `spec_id` and re-runs the spec whenever it opens. A snapshot link stores the `spec_id` and `content_version`, and the site pins the snapshot when it can. A Studio canvas or card link is live or a snapshot, as its owner chose, and its embed follows the same choice. A Chat + Canvas link is always a snapshot, and Studio links made before live links existed are snapshots. [Use the website](../start/use-the-website.md#share-a-result) covers the choice.
- A download is named `dfo_<sources>_<YYYY-MM-DD>_<format>_<version>.zip`, where `<version>` is the first six characters of the `content_version` after `cv_`. Its `datapackage.json` contains the full `spec_id`. [The data bundle](bundle.md) lists the files and their names.
- The DFO MCP server's `get_data` tool returns a frame reference, `{spec_id, content_version}`, which every analysis tool accepts. <!-- TODO: link the DFO MCP server guide when it is public. -->

## Reproduce the exact rows in code

Keep both ids with a script, notebook, or replication package. The `content_version` fetches the exact rows you used for as long as the DFO keeps the snapshot. The `spec_id` re-runs the spec on current data after the snapshot expires, and those rows may differ from the ones you used.

Use a snapshot link to cite the data in a report. [Cite the DFO](cite.md) shows the format.

## Next

- [The data bundle](bundle.md) lists what a download contains, including the call that reproduces it.
- [Use the website](../start/use-the-website.md#share-a-result) shows how to pick between the two kinds of links on `/data`.
