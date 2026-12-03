---
description: Why each DFO dataset carries a spec_id for the question and a content_version for the answer, and what that buys a reader who wants to check a figure a year later.
template: essay
status: draft
date: "2026-12-03"
author: The DFO team
tags: [data model, provenance]
---

# Two ids for every number

A figure in a report is a claim about the world at one moment. "Health spending per person in Kenya was 274 international dollars in 2023" is true of the World Bank's data as it stood when someone looked. When the World Bank revises the series, the same question has a new answer, and the old figure becomes hard to check.

The DFO gives every dataset two ids to keep those apart. The `spec_id` names the question: what is measured, where and when. The `content_version` names one answer to it: the exact rows retrieved at one moment.

## The question stays put

A `spec_id` stays the same when the data changes. A live chart, a shared link and an embed all hold the question, so each reader sees the newest answer. [Analyse in Studio](../use/studio.md) shows a chart that holds the question.

## The answer can be checked

A `content_version` is pinned. A snapshot link, a download and every MCP answer name it, so a reader can fetch the same rows later and see whether the figure still holds. [Versions and snapshots](../data/versions.md) shows the calls.

> [!NOTE] This essay is a draft. The sections below are placeholders for the full text.

## What it costs

Draft: storage for retained versions, and what a version expiry means for a citation.

## What we would do differently

Draft.
