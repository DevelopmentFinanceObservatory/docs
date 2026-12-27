---
description: Rate limits with and without a free DFO API key, how to create a secret or publishable key, send it, and handle a refused call.
---

# Keys and limits

You can call the DFO API without a key. Without one, a script gets 20 calls a minute on the API and 1,000 a day, counted by its IP address. A free API key raises that to 600 calls a minute and 10,000 a day, counted for your account. A key is secret, for code that runs on a server, or publishable, for a web page that calls the API from the visitor's browser.

## Limits

| Caller                                      | Calls a minute                                       | Calls a day (UTC)                                            |
| ------------------------------------------- | ---------------------------------------------------- | ------------------------------------------------------------ |
| Script without a key                        | 20 on the API, 300 on dataset routes, per IP address | 1,000 on the API and 1,000 on dataset routes, per IP address |
| API key                                     | 600 on the API, 600 on dataset routes, per account   | 10,000 per account across the API and dataset routes         |
| Browser visitor                             | 120 on the API, 300 on dataset routes, per visitor   | 1,000 on the API and 1,000 on dataset routes, per visitor    |
| All callers without a key at one IP address | 240 on the API, 500 on dataset routes                | 5,000 on the API and 5,000 on dataset routes                 |

Dataset routes are the paths below `/api/v1/datasets/`, which read and analyse datasets. Calls to `/api/v1/datasets` itself build a dataset and count against the API limit. A browser counts as a visitor once it loads a page on developmentfinance.org and receives a cookie. Scripts call the API directly and use the unkeyed script limit.

An account can have up to five keys, secret and publishable together. All keys on an account share the account's limits, and replacing a key does not reset them. To ask for higher limits or more keys, write to [data@one.org](mailto:data@one.org).

The API also sets three daily write limits (UTC): 100 pins, 250 shares, and 500 card writes. Without a key they count per IP address, and with a key per account.

The MCP server at `https://developmentfinance.org/mcp` allows 300 requests a minute per IP address, and an API key does not change that limit.

## Create a key

1. Sign in at [developmentfinance.org](https://developmentfinance.org).
1. Open the account menu and select **API keys**.
1. Select **Create API key**, give the key a name, such as `Data pipeline`, and choose its kind (see [Choose a kind](#choose-a-kind)). For a publishable key, list its allowed origins.
1. Select **Create**, copy the key, then select **Close**. The panel shows the whole key once, and the DFO keeps only a hash of it. A secret key starts with `dfo_k_` and a publishable key with `dfo_p_`. Both are 52 characters long.

The panel shows how many calls your account has made today against its daily limit. To revoke a key, select **Delete** on its card. To replace one, create the new key, move your code to it, then delete the old one.

## Choose a kind

Use a secret key (`dfo_k_`) in scripts, pipelines, notebooks and servers. Keep it out of any page a visitor can open, because anyone who reads it can spend your account's limits.

Use a publishable key (`dfo_p_`) in a web page that calls the API from the visitor's browser. The key is in the page source, so anyone can read it. What it adds is a list of allowed origins: a call that uses it must come from a page on one of them.

## Publishable keys and origins

A publishable key lists 1 to 20 allowed origins. An origin is a scheme, a host, and a port if the page uses a non-default one, as in `https://example.org` or `http://localhost:3000`. The match is exact, so `https://example.org` does not cover `https://www.example.org` or `http://example.org`. These rules apply:

- Use `https`. The exceptions are `http://localhost` and `http://127.0.0.1`, on any port, for local development.
- Leave out paths and wildcards. List every subdomain.

To change the list, edit the key's origins in the account panel. An edit takes up to a minute to apply.

A page on a listed origin sends the key in a request header, as `Authorization: Bearer dfo_p_...` or `X-API-Key: dfo_p_...`, and can read the response:

```javascript
const base = "https://developmentfinance.org/api/v1/datasets";
const version = "spec_3c6c8e8b57cceb3350ba19c3b59df1f1/cv_b8706e8a1459d68a2b78114986e03b83";
const response = await fetch(`${base}/${version}`, {
  headers: { Authorization: `Bearer ${PUBLISHABLE_KEY}` },
});
const manifest = await response.json();
```

The TypeScript client does the same: `new Client({ apiKey: "dfo_p_..." })`.

A call with a publishable key from another origin, or with no `Origin` header, returns `403` with the code `origin_not_allowed`. The refusal does not count against your limits, and retrying does not change it. Send the call from a listed origin, or add the origin to the key.

The origin list stops other sites' pages from using your key. It does not stop a script that copies the key and sends any `Origin` header. What a copied key can spend is your account's limits, which every key on the account shares. Delete a publishable key that is being misused, and create a new one.

## Send the key

:::tabs

::tab{label="Python"}

Store the key once and every client on the machine sends it.

```bash
dfo auth login
```

The client checks three places in order and uses the first key it finds: `dfo.Client(api_key=...)`, the `DFO_API_KEY` environment variable, and the stored key. `dfo auth status` shows which key the client sends.

::tab{label="TypeScript"}

`new Client({ apiKey })` takes the key in code. Without that option, `new Client()` checks the `DFO_API_KEY` environment variable and falls back to the credentials file that the Python client's `dfo auth login` writes. In a browser the client accepts a publishable key and refuses a secret one, which every visitor could read.

::tab{label="HTTP"}

Send the key in either request header:

```text
Authorization: Bearer dfo_k_...
X-API-Key: dfo_k_...
```

The server does not read keys from the query string and refuses any call that sends two different keys.

:::

Keep a secret key out of web pages, shared notebooks, and public repositories. If a secret key leaks, delete it.

## When a call is refused

Every response on a limited route has three headers: `X-RateLimit-Limit`, `X-RateLimit-Remaining`, and `X-RateLimit-Reset` (the seconds until the window resets). A refused call returns an error response whose `code` gives the cause.

| Status | `code`                | What to do                                                                                                                                                                                                             |
| ------ | --------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 429    | `rate_limited`        | Wait the seconds in `Retry-After`, then retry the call.                                                                                                                                                                |
| 429    | `allowance_exhausted` | A daily limit is reached. It resets at 00:00 UTC, and `Retry-After` gives the seconds until then. Sending a key replaces the unkeyed daily call limit with the account's 10,000 a day. The write limits do not change. |
| 403    | `origin_not_allowed`  | A publishable key was sent from a page whose origin is not on its list, or with no `Origin` header. Call from a listed origin, or add the origin to the key. The call does not count against your limits.              |
| 401    | `invalid_api_key`     | The key is unknown, deleted, or truncated. Fix the key, or omit it.                                                                                                                                                    |
| 400    | `request_invalid`     | The two key headers contain different keys. Send one.                                                                                                                                                                  |

When a call returns `rate_limited`, the Python and TypeScript clients wait and retry if `Retry-After` is 60 seconds or less and the call's deadline allows. Otherwise they raise `RateLimitError`. They raise `QuotaExceededError` for `allowance_exhausted` and `AuthenticationError` for `invalid_api_key`.

## Next

- [SDK quickstart](../start/quickstart.md)
- [Call the API directly](api.md)
