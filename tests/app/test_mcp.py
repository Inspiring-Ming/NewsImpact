"""The MCP server (app/mcp.py): other AI assistants get the same read-only tools over the
same data."""

import json

import anyio
from mcp import Client

from newsimpact.app.config import Settings
from newsimpact.app.demo import run_demo
from newsimpact.app.mcp import build_server
from newsimpact.app.wiring import build_services


def _demo():  # type: ignore[no-untyped-def]
    svc = build_services(Settings(env="test", profile="demo"))
    run_demo(svc)
    return svc


def test_mcp_clients_get_the_same_tools_over_the_same_data() -> None:
    svc = _demo()

    async def session() -> tuple[set[str], dict[str, object], bool]:
        async with Client(build_server(svc)) as client:
            names = {t.name for t in (await client.list_tools()).tools}
            listed = await client.call_tool("list_events", {"days": 3650})
            first = json.loads(listed.content[0].text)[0]  # type: ignore[union-attr]
            bad = await client.call_tool("no_such_tool", {})
            return names, first, bool(bad.is_error)

    names, first, bad_is_error = anyio.run(session)
    assert names == {"find_company", "list_events", "get_event", "search_articles"}
    assert first["event_id"] and bad_is_error
