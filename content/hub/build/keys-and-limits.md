---
description: Rate limits with and without a free DFO API key, how to create and send one, and how to handle a refused call.
---

# Keys and limits

You can call the DFO API without a key. Without one, a script gets 20 calls a minute on the API and 1,000 a day, counted by its network address. A free API key raises that to 600 calls a minute and 10,000 a day, counted for your account.

## Limits

| Caller                                   | Calls a minute                                     | Calls a day (UTC)                                         |
| ---------------------------------------- | -------------------------------------------------- | --------------------------------------------------------- |
| Script without a key                     | 20 on the API, 300 on dataset routes, per address  | 1,000 on the API and 1,000 on dataset routes, per address |
| API key                                  | 600 on the API, 600 on dataset routes, per account | 10,000 per account across the API and dataset routes      |
| Browser visitor                          | 120 on the API, 300 on dataset routes, per visitor | 1,000 on each, per visitor                                |
| All callers without a key at one address | 240 on the API, 500 on dataset routes              | 5,000 on each                                             |

Dataset routes are the paths below `/api/v1/datasets/`, which read and analyse datasets. Calls to `/api/v1/datasets` itself build a dataset and count against the API limit. A browser counts as a visitor once it loads a page on developmentfinance.org and receives a cookie. Scripts call the API directly and use the unkeyed script limit.

An account holds up to five keys, so each script can have its own. All keys on an account share one quota, and replacing a key keeps the day's count. To ask for higher limits, write to [data@one.org](mailto:data@one.org).

The API also sets daily UTC limits on three kinds of write, counted per address without a key and per account with one: 100 pinned copies of a dataset, 250 shares, and 500 card writes.

The MCP server at `https://developmentfinance.org/mcp` allows 300 requests a minute per address, and an API key does not change that limit.

## Create a key

1. Sign in at [developmentfinance.org](https://developmentfinance.org).
1. Open the account menu and select **API keys**.
1. Select **Create API key**, give the key a name, such as `Data pipeline`, and select **Create**.
1. Copy the key, then select **Close**. The panel shows the whole key once, and the DFO keeps only a hash of it. A key starts with `dfo_k_` and is 52 characters long.

The panel shows how many calls your account has made today against its daily quota. To revoke a key, select **Delete** on its card. To replace one, create the new key, move your code to it, then delete the old one.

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

Send the key in either request header:

```text
Authorization: Bearer dfo_k_...
X-API-Key: dfo_k_...
```

The server does not read keys from the query string and refuses any call that sends two different keys.

:::

Keep the key out of web pages, shared notebooks, and public repositories. If a key leaks, delete it.

## When a call is refused

Every response on a limited route carries three headers: `X-RateLimit-Limit`, `X-RateLimit-Remaining`, and `X-RateLimit-Reset` (the seconds until the window resets). A refused call returns a problem document whose `code` says what happened.

| Status | `code`                | What to do                                                                                                                                                                                                               |
| ------ | --------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| 429    | `rate_limited`        | Wait the seconds in `Retry-After`, then retry the call.                                                                                                                                                                  |
| 429    | `allowance_exhausted` | A daily allowance is spent. It resets at 00:00 UTC, and `Retry-After` gives the seconds until then. Sending a key replaces the unkeyed daily call limit with the account's 10,000 a day. Write allowances stay the same. |
| 401    | `invalid_api_key`     | The key is unknown, deleted, or cut short. Fix the key, or omit it.                                                                                                                                                      |
| 400    | `request_invalid`     | The two key headers carry different keys. Send one.                                                                                                                                                                      |

When a call receives `rate_limited`, the Python and TypeScript clients wait and retry if `Retry-After` is 60 seconds or less and the call's deadline allows. Otherwise they raise `RateLimitError`. They raise `QuotaExceededError` for `allowance_exhausted` and `AuthenticationError` for `invalid_api_key`.

## Next

- [SDK quickstart](quickstart.md)
- [Call the HTTP API directly](http-api.md)
