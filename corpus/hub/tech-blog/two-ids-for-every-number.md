---
description: Why a DFO dataset has a spec_id for the spec and a content_version for the rows, and how that helps a reader who wants to check a number a year later.
template: essay
status: draft
date: "2026-12-03"
author: The DFO team
tags: [data model, provenance]
---

# Two ids for every number

A number in a report is a claim about the world at one moment. "Health spending per person in Kenya was 274 international dollars in 2023" is true of the World Bank's data as it stood when someone looked. When the World Bank revises its data, the same question has a new answer, and the old number becomes hard to check.

The DFO gives every dataset two ids. The `spec_id` identifies the spec: the indicator, the places, the years, and the source. The `content_version` identifies the exact rows built from that spec at one moment.

## The `spec_id` is stable

A `spec_id` stays the same when the data changes. A live chart, a live link, and an embed all include the `spec_id`, so readers see the newest version. [Use the website](../start/use-the-website.md#share-a-result) describes the live link, which fetches the newest version whenever it opens.

## The rows can be checked

A `content_version` identifies the exact rows. The DFO keeps those rows for at least 30 days, and indefinitely once the version is pinned. A download from /data and a snapshot link both pin the version. A snapshot link, a download, and every MCP answer include it, so a reader can fetch the same rows later and see whether the number has changed. [Versions and snapshots](../data/versions.md) shows the calls.

> [!NOTE] This essay is a draft. The sections below are placeholders for the full text.

## What it costs

Draft: storage for retained versions, and what a version expiry means for a citation.

## What we would do differently

Draft.
