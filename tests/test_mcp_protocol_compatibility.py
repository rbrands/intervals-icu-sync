import json
import os
import runpy
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx2
from mcp.server.mcpserver import MCPServer

from webservice import mcp_server


REPO_ROOT = Path(__file__).resolve().parents[1]
MODERN_VERSION = "2026-07-28"
MODERN_META = {
    "io.modelcontextprotocol/protocolVersion": MODERN_VERSION,
    "io.modelcontextprotocol/clientCapabilities": {},
}
AUTH_HEADERS = {
    "X-Intervals-Athlete-Id": "test-athlete",
    "X-Intervals-Api-Key": "test-key",
}


def rpc_result(response):
    if response.headers["content-type"].startswith("text/event-stream"):
        messages = [
            json.loads(line.removeprefix("data: "))
            for line in response.text.splitlines()
            if line.startswith("data: ") and line.removeprefix("data: ").strip()
        ]
        return next(message for message in messages if message.get("id") == 1)
    return response.json()


class McpProtocolCompatibilityTests(unittest.IsolatedAsyncioTestCase):
    async def test_hosted_modern_and_legacy_requests(self):
        async with mcp_server.mcp.session_manager.run():
            async with httpx2.AsyncClient(
                transport=httpx2.ASGITransport(app=mcp_server.app),
                base_url="http://localhost:8000",
                headers={"Accept": "application/json, text/event-stream"},
            ) as client:
                for version in ("2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25", MODERN_VERSION):
                    with self.subTest(version=version):
                        headers = {"MCP-Protocol-Version": version, **AUTH_HEADERS}
                        params = {}
                        if version == MODERN_VERSION:
                            headers["Mcp-Method"] = "tools/list"
                            params["_meta"] = MODERN_META
                        response = await client.post(
                            "/mcp",
                            headers=headers,
                            json={"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": params},
                        )
                        self.assertEqual(response.status_code, 200, response.text)
                        message = rpc_result(response)
                        self.assertNotIn("error", message)
                        tools = {tool["name"]: tool for tool in message["result"]["tools"]}
                        self.assertIn("prepare_week_data", tools)
                        self.assertIn("checks", tools["check_athlete_data"]["outputSchema"]["properties"])
                        self.assertNotIn("mcp-session-id", response.headers)

                response = await client.post(
                    "/mcp",
                    headers={"MCP-Protocol-Version": "2025-11-25", **AUTH_HEADERS},
                    json={
                        "jsonrpc": "2.0", "id": 1, "method": "initialize",
                        "params": {
                            "protocolVersion": "2025-11-25", "capabilities": {},
                            "clientInfo": {"name": "regression-test", "version": "1"},
                        },
                    },
                )
                self.assertEqual(response.status_code, 200, response.text)
                self.assertEqual(rpc_result(response)["result"]["protocolVersion"], "2025-11-25")

                response = await client.post(
                    "/mcp",
                    headers={
                        "MCP-Protocol-Version": MODERN_VERSION,
                        "Mcp-Method": "tools/call",
                        "Mcp-Name": "check_athlete_data",
                        **AUTH_HEADERS,
                    },
                    json={
                        "jsonrpc": "2.0", "id": 1, "method": "tools/call",
                        "params": {
                            "name": "check_athlete_data",
                            "arguments": {"athlete_data": json.dumps({
                                "current_date": "2026-12-30",
                                "week_starting": "2026-12-28",
                                "lookback_days": 7,
                            })},
                            "_meta": MODERN_META,
                        },
                    },
                )
                self.assertEqual(response.status_code, 200, response.text)
                result = rpc_result(response)["result"]
                self.assertFalse(result.get("isError", False))
                self.assertIn("checks", result["structuredContent"])
                self.assertEqual(json.loads(result["content"][0]["text"]), result["structuredContent"])

                for path, auth_headers in (
                    ("/mcp", AUTH_HEADERS),
                    ("/test-athlete/test-key/mcp", {}),
                    ("/mcp", {"Authorization": "Bearer test-token"}),
                ):
                    with (
                        self.subTest(path=path, auth_headers=tuple(auth_headers)),
                        patch.object(mcp_server._oauth, "get_credentials", return_value=("test-athlete", "test-key")),
                        patch.object(mcp_server, "get_library_folders", return_value=[]) as folders,
                        patch.object(mcp_server, "get_library_workouts", return_value=[]) as workouts,
                    ):
                        response = await client.post(
                            path,
                            headers={
                                "MCP-Protocol-Version": MODERN_VERSION,
                                "Mcp-Method": "tools/call",
                                "Mcp-Name": "list_library_workouts",
                                **auth_headers,
                            },
                            json={
                                "jsonrpc": "2.0", "id": 1, "method": "tools/call",
                                "params": {"name": "list_library_workouts", "arguments": {}, "_meta": MODERN_META},
                            },
                        )
                        self.assertEqual(response.status_code, 200, response.text)
                        result = rpc_result(response)["result"]
                        self.assertFalse(result.get("isError", False))
                        self.assertEqual(json.loads(result["content"][0]["text"])["athlete_id"], "test-athlete")
                        folders.assert_called_once_with("test-key", "test-athlete")
                        workouts.assert_called_once_with("test-key", "test-athlete")

                response = await client.post(
                    "/mcp",
                    headers={"MCP-Protocol-Version": "2099-01-01", **AUTH_HEADERS},
                    json={"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}},
                )
                self.assertEqual(response.status_code, 400, response.text)
                self.assertIn("error", response.json())

    async def test_modern_requests_still_require_authentication(self):
        with patch.object(mcp_server, "_DEV_MODE", False):
            async with httpx2.AsyncClient(
                transport=httpx2.ASGITransport(app=mcp_server.app),
                base_url="http://localhost:8000",
            ) as client:
                response = await client.post(
                    "/mcp",
                    headers={"MCP-Protocol-Version": MODERN_VERSION},
                    json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
                )
        self.assertEqual(response.status_code, 401)
        self.assertIn("oauth-protected-resource", response.headers["www-authenticate"])

    def test_local_sse_startup_preserves_explicit_transport_settings(self):
        with (
            patch.dict(os.environ, {
                "MCP_TRANSPORT": "sse",
                "FASTMCP_HOST": "127.0.0.1",
                "FASTMCP_PORT": "8765",
                "FASTMCP_ALLOWED_HOST": "test.example",
                "INTERVALS_API_KEY": "test-key",
                "ATHLETE_ID": "test-athlete",
            }),
            patch.object(MCPServer, "run") as run,
        ):
            runpy.run_path(str(REPO_ROOT / "scripts" / "mcp_server.py"), run_name="__main__")
        kwargs = run.call_args.kwargs
        self.assertEqual(kwargs["transport"], "sse")
        self.assertEqual((kwargs["host"], kwargs["port"]), ("127.0.0.1", 8765))
        self.assertIn("test.example", kwargs["transport_security"].allowed_hosts)


if __name__ == "__main__":
    unittest.main()
