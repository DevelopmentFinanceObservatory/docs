---
description: Rate limits with and without a free DFO API key, how to create and send one, and how to handle a refused call.
---

# Keys and limits

You can call the DFO API without a key. A free API key identifies your account and gives you a separate limit. All keys on the account share that limit.

## Limits

Search, builds, writes, and large reads have separate limits. Check the current values for your deployment before scheduling a batch.

```bash
curl -fsS https://developmentfinance.org/v2 | jq '.limits'
```

A search uses one unit of the daily limit per part. A version request that starts a build counts towards the daily build limit. Reusing an existing version or joining a build already in progress saves a build.

Replacing a key does not reset your limit. To ask for more capacity, write to [data@one.org](mailto:data@one.org).

## Create a key

1. Sign in at [developmentfinance.org](https://developmentfinance.org).
1. Open the account menu and select **API keys**.
1. Select **Create API key**, give the key a name, such as `Data pipeline`, and select **Create**.
1. Copy the key, then select **Close**. The panel shows the whole key once, and the DFO keeps only a hash of it. A key starts with `dfo_k_` and is 52 characters long.

The panel shows how many calls your account has made today against its daily limit. To revoke a key, select **Delete** on its card. To replace one, create the new key, move your code to it, then delete the old one.

## Send the key

:::tabs

::tab{label="Python"}

Store the key once and every client on the machine sends it.

```bash
dfo auth login
```

The client checks three places in order and uses the first key it finds: `dfo.Client(api_key=...)`, the `DFO_API_KEY` environment variable, and the stored key. `dfo auth status` shows which key the client sends.

::tab{label="TypeScript"}

`new Client({ apiKey })` takes the key in code. Without that option, `new Client()` checks the `DFO_API_KEY` environment variable and falls back to the credentials file that the Python client's `dfo auth login` writes. The client refuses an API key in a browser, where every visitor could read it.

::tab{label="HTTP"}

Use the bearer token in the `Authorization` header.

```text
Authorization: Bearer dfo_k_...
```

The `X-API-Key` header accepts the same key. A call that sends two different keys, or repeats either header, is refused. Keep keys out of query strings.

:::

Keep the key out of web pages, shared notebooks, and public repositories. If a key leaks, delete it.

## When a call is refused

A counted response can include `X-RateLimit-Limit`, `X-RateLimit-Remaining`, and `X-RateLimit-Reset`. Cached responses can omit these headers. For a refused call, read the problem's `code`.

| Status | Code                  | What to do                                                            |
| ------ | --------------------- | --------------------------------------------------------------------- |
| 429    | `rate_limited`        | Wait for the number of seconds in `Retry-After` before retrying.      |
| 429    | `allowance_exhausted` | Wait for the daily limit to reset. Check `Retry-After` for the delay. |
| 401    | `invalid_api_key`     | Check whether the key has been truncated or deleted.                  |
| 400    | `request_invalid`     | Check the parameter the problem names. Send one API key in each call.   |
