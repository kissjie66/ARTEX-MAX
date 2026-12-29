"""Minimal MCP stdio JSON-RPC 2.0 server core (stdlib only)."""
import json
import sys
import traceback


class MCPServer:
    def __init__(self, name, version="1.0.0"):
        self.name = name
        self.version = version
        self.tools = {}

    def tool(self, name, description, input_schema):
        def deco(fn):
            self.tools[name] = {"fn": fn, "description": description, "schema": input_schema}
            return fn
        return deco

    def _ok(self, msg_id, result):
        return {"jsonrpc": "2.0", "id": msg_id, "result": result}

    def _err(self, msg_id, code, message):
        return {"jsonrpc": "2.0", "id": msg_id, "error": {"code": code, "message": message}}

    def handle(self, req):
        method = req.get("method")
        msg_id = req.get("id")
        params = req.get("params") or {}
        if method == "initialize":
            return self._ok(msg_id, {
                "protocolVersion": "2025-06-18",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": self.name, "version": self.version},
            })
        if method in ("notifications/initialized", "notifications/cancelled"):
            return None
        if method == "ping":
            return self._ok(msg_id, {})
        if method == "tools/list":
            return self._ok(msg_id, {"tools": [
                {"name": k, "description": v["description"], "inputSchema": v["schema"]}
                for k, v in self.tools.items()
            ]})
        if method == "tools/call":
            name = params.get("name")
            args = params.get("arguments") or {}
            if name not in self.tools:
                return self._err(msg_id, -32602, f"unknown tool: {name}")
            try:
                out = self.tools[name]["fn"](**args)
                text = out if isinstance(out, str) else json.dumps(out, ensure_ascii=False, indent=1)
                return self._ok(msg_id, {"content": [{"type": "text", "text": text}], "isError": False})
            except Exception as e:  # noqa
                return self._ok(msg_id, {
                    "content": [{"type": "text", "text": f"ERROR: {e}\n{traceback.format_exc()}"}],
                    "isError": True,
                })
        if msg_id is None:
            return None
        return self._err(msg_id, -32601, f"method not found: {method}")

    def serve(self):
        for line in sys.stdin:
            line = line.strip()
            if not line:
                continue
            try:
                req = json.loads(line)
            except Exception:
                sys.stderr.write("bad json\n")
                continue
            resp = self.handle(req)
            if resp is not None:
                sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
                sys.stdout.flush()
