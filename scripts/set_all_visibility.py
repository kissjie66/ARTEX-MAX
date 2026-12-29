import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import amx

skills = amx.call("GET", "/api/skills")
items = skills if isinstance(skills, list) else skills.get("skills") or []
names = sorted(x.get("name") if isinstance(x, dict) else x for x in items)
print("skills:", len(names))

resp = amx.call("GET", "/api/mcp")
servers = resp if isinstance(resp, list) else resp.get("servers", [])
mcps = [s["id"] for s in servers if s.get("enabled")]
print("enabled mcp ids:", mcps, [s["name"] for s in servers if s.get("enabled")])

agents = amx.call("GET", "/api/agents")
alist = agents if isinstance(agents, list) else agents.get("agents", [])
keys = [a["key"] for a in alist]
print("agents:", keys)
for k in keys:
    body = {"mcp": mcps, "skill": names}
    try:
        r = amx.call("PUT", f"/api/agents/{k}/visibility", body)
        print("ok", k, str(r)[:60])
    except SystemExit as e:
        print("ERR", k, str(e)[:200])
