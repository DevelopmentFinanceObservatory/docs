---
description: Connect an agent in code to the DFO's MCP server using the Claude API or an MCP client library, and handle refusals, the time limit, and the rate limit.
---

# Build an agent

The DFO's MCP server gives an agent tools to find development-finance data, fetch it with its source, and analyse it. It needs no key or sign-in and works with any client that speaks MCP over streamable HTTP:

```text
https://developmentfinance.org/mcp
```

Leave the trailing slash off the address. `/mcp/` returns a redirect that some clients do not follow.

Use the MCP server when a model decides which data to fetch. When your code knows the question, the [Python or TypeScript SDK](quickstart.md) is simpler and returns the table directly.

## Connect

:::tabs

::tab{label="Claude API"}

The Claude API's MCP connector calls the server for you, so your code sends one request and reads the answer. It needs the `mcp-client-2025-11-20` beta, an `mcp_servers` entry, and a matching `mcp_toolset` tool.

```python
import anthropic

client = anthropic.Anthropic()

response = client.beta.messages.create(
    model="claude-opus-5-5",
    max_tokens=4096,
    betas=["mcp-client-2025-11-20"],
    mcp_servers=[
        {"type": "url", "url": "https://developmentfinance.org/mcp", "name": "dfo"}
    ],
    tools=[{"type": "mcp_toolset", "mcp_server_name": "dfo"}],
    messages=[
        {"role": "user", "content": "What is health spending per person in Kenya?"}
    ],
)
print(response.content[-1].text)
```

The response holds the tool calls Claude made (`mcp_tool_use` and `mcp_tool_result` blocks) before its answer.

::tab{label="Python MCP client"}

With the [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk) (`pip install mcp`), your code makes the calls and passes the results to whichever model you use.

```python
import asyncio

from mcp import Client


async def main():
    async with Client("https://developmentfinance.org/mcp") as client:
        tools = await client.list_tools()
        print([tool.name for tool in tools.tools])

        result = await client.call_tool(
            "search",
            {
                "parts": [
                    {"variable": "health spending per person", "entities": [{"text": "Kenya"}]}
                ],
                "raw_query": "health spending per person in Kenya",
            },
        )
        print(result.content[0].text)


asyncio.run(main())
```

::tab{label="TypeScript MCP client"}

With the [MCP TypeScript SDK](https://github.com/modelcontextprotocol/typescript-sdk) (`npm install @modelcontextprotocol/sdk`), your code connects over streamable HTTP, calls the tools, and passes the results to your model.

```ts
import { Client } from "@modelcontextprotocol/sdk/client/index.js";
import { StreamableHTTPClientTransport } from "@modelcontextprotocol/sdk/client/streamableHttp.js";

const client = new Client({ name: "my-agent", version: "1.0.0" });
await client.connect(
  new StreamableHTTPClientTransport(new URL("https://developmentfinance.org/mcp")),
);

const { tools } = await client.listTools();
console.log(tools.map((tool) => tool.name));

const result = await client.callTool({
  name: "search",
  arguments: {
    parts: [{ variable: "health spending per person", entities: [{ text: "Kenya" }] }],
    raw_query: "health spending per person in Kenya",
  },
});
console.log(result.content[0].text);
await client.close();
```

:::

In the MCP client examples, `search` returns its reading of the question and the spec id that `get_data` takes:

```text
"Kenya's health expenditure per capita in international dollars, 2000 to 2023. World Development Indicators."  [spec_0002907ee44bf25fc98f343372614a84]
confidence high · 24 observations · has data
```

Read the tool list from the server at run time, because the available tools can change. The tools table in [Connect your AI assistant](../../dfo-ai/connect.md#tools) lists them.

## Load DFO skills

Tool descriptions tell a model what each tool does. Skills tell it how to choose and interpret DFO data, such as which measure of aid answers a question. A `search` result names the skills that apply to its data, and `get_skill` loads a skill by id. [Use skills in your own agent](../skills/use-in-your-agent.md) covers loading skills over MCP or from the skills repository.

## Handle refusals

When the server refuses a call, it returns a tool result marked as an error (`isError` in the protocol). Its text gives the reason, and its structured content carries fields your code can act on:

```json
{
  "code": "definition_not_held",
  "retry_mode": "correct_and_retry",
  "message": "No definition held for 'spec_00000000000000000000000000000000'. ...",
  "fix": {"definition_id": "spec_00000000000000000000000000000000", "next_step": "search"},
  "retry_after_s": null
}
```

`retry_mode` tells your loop what to do next:

| `retry_mode`         | What to do                                                                                 |
| -------------------- | ------------------------------------------------------------------------------------------ |
| `correct_and_retry`  | Change the arguments as `fix` says, then call again.                                       |
| `refresh_then_retry` | The underlying data changed. Run the step `fix` names (often `get_data`), then call again. |
| `retry_after_delay`  | Wait `retry_after_s` seconds, then repeat the call with the same arguments.                |
| `do_not_retry`       | Stop and tell the user. Repeating the call returns the same refusal.                       |

With the Claude API's MCP connector, Claude reads each refusal and acts on it, so your code needs no refusal handler. With an MCP client, your loop can wait and retry on `retry_after_delay` itself and pass every other refusal to the model as the tool result. The refusal text is written for a model to follow.

## Time and rate limits

Every tool call responds within 45 seconds, so set your MCP client's tool-call timeout higher. A large `get_data` request can take longer upstream. Near the 45-second limit, the server refuses the call with code `operation_still_processing` and `retry_mode` set to `retry_after_delay` while the work continues. Repeating the call with the same arguments picks up the same work.

The site allows 300 requests a minute to `/mcp` from one network address, and an API key does not change that limit. Above 300 requests a minute, the server returns HTTP 429 with a `Retry-After` header in seconds. When the server is busy across all callers, it refuses the call with code `rate_limited`, `retry_mode` set to `retry_after_delay`, and a wait time in `retry_after_s`.
