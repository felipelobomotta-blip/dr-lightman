from pathlib import Path
import sys
import os
import json
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from lightman.companion import Companion


class Bridge(unittest.TestCase):
    def setUp(self):
        self.link = Companion()
        self.secret, self.status = self.link.control({"op": "open", "confirm": True})
        self.addCleanup(self.link.clear)
        self.owner = self.secret["owner"]
        self.token = self.secret["token"]

    def control(self, op, **kwargs):
        return self.link.control(dict(op=op, owner=self.owner, **kwargs))

    def rpc(self, method, **params):
        return self.link.exchange(
            self.token, dict(jsonrpc="2.0", id=1, method=method, params=params)
        )

    def call(self, name, **kwargs):
        return self.rpc("tools/call", name=name, arguments=kwargs)[0]["result"]

    @patch("lightman.companion.open_claude")
    def test_interactive_launch_is_bound_to_owner_and_port(self, launch):
        body = dict(op="launch_claude", owner=self.owner)
        self.assertEqual(self.link.control(dict(body, owner=self.token), 3456)[1], 403)
        with self.assertRaises(ValueError):
            self.link.control(dict(body, command="other"), 3456)
        launch.assert_not_called()
        self.assertEqual(self.link.control(body, 3456)[1], 200)
        launch.assert_called_once_with(3456, self.token)
        self.assertEqual(self.link.control(body, 3456)[1], 429)
        self.control("close")
        self.assertEqual(self.link.control(body, 3456)[1], 403)

    @unittest.skipUnless(os.name == "nt", "Windows interactive client only")
    @patch("lightman.companion.subprocess.Popen")
    @patch("lightman.companion.Path.is_file", return_value=True)
    def test_no_headless_prompt(self, exists, launch):
        from lightman.companion import open_claude

        open_claude(3456, self.token)
        args = launch.call_args.args[0]
        self.assertEqual(args[1:-1], ["--strict-mcp-config", "--mcp-config"])
        self.assertFalse(launch.call_args.kwargs["shell"])
        self.assertEqual(
            json.loads(args[-1])["mcpServers"]["lie-to-me"]["url"],
            "http://127.0.0.1:3456/mcp/" + self.token,
        )

    def test_session(self):
        self.assertEqual(self.status, 200)
        self.assertNotEqual(self.owner, self.token)
        self.assertEqual(self.link.control(dict(op="open", confirm=True))[1], 409)
        self.assertEqual(self.link.control(dict(op="poll", owner=self.token))[1], 403)
        self.assertEqual(self.link.exchange(self.owner, {})[1], 404)
        self.assertEqual(
            self.link.exchange(
                self.token, dict(jsonrpc="2.0", method="notifications/initialized")
            )[1],
            202,
        )
        self.assertEqual(
            self.rpc("initialize", protocolVersion="2025-06-18")[0]["result"][
                "protocolVersion"
            ],
            "2025-06-18",
        )
        self.assertEqual(len(self.rpc("tools/list")[0]["result"]["tools"]), 2)
        self.assertEqual(self.rpc("resources/list")[0]["error"]["code"], -32601)
        self.assertTrue(self.call("read_context")["isError"])
        self.assertTrue(self.call("run_command", command="not a tool")["isError"])

    def test_withdraw_and_revision(self):
        first = self.control("share", packet="First turn")[0]
        second = self.control("share", packet="Other turn")[0]
        snapshot = self.call("read_context")
        self.assertNotIn("First turn", str(snapshot))
        self.assertNotIn(self.owner, str(snapshot))
        self.assertIn("Other turn", str(snapshot))
        fields = dict(summary="Example", evidence_gap="Unknown", follow_up="What time?")
        self.assertTrue(self.call("return_review", **first, **fields)["isError"])
        self.assertTrue(
            self.call("return_review", **second, **fields, other="extra")["isError"]
        )
        self.assertFalse(self.call("return_review", **second, **fields)["isError"])
        self.assertTrue(self.call("return_review", **second, **fields)["isError"])
        self.assertEqual(self.control("poll")[0]["review"], fields)
        self.control("withdraw")
        self.assertTrue(self.call("read_context")["isError"])
        self.assertIsNone(self.control("poll")[0]["review"])
        self.assertEqual(self.control("close")[1], 200)
        self.assertEqual(self.rpc("tools/list")[1], 404)

    def test_expiry_and_limits(self):
        with self.assertRaises(ValueError):
            self.control("share", packet="x" * 4001)
        self.control("share", packet="Erase me")
        with patch("lightman.companion.monotonic", return_value=self.link.deadline):
            self.assertEqual(self.rpc("tools/list")[1], 404)
        self.assertFalse(self.link.packet)
        self.assertEqual(self.control("share", packet="hello")[1], 403)
