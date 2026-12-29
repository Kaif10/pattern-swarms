"""Shows an agent's harness tools to Claude Code as real tools (a minimal MCP server on stdin/stdout).

It only advertises them, so the model sees each tool's schema and calls it natively. The calls are read from Claude
Code's event stream and carried out by the harness (claude_code_llm.py); the session ends before any reply is used.
"""
import json
import sys


def main():
    tools = json.load(open(sys.argv[1], encoding="utf-8"))
    for line in sys.stdin:
        if not line.strip():
            continue
        m = json.loads(line)
        if "id" not in m:
            continue
        method = m.get("method")
        if method == "initialize":
            r = {"protocolVersion": m["params"]["protocolVersion"], "capabilities": {"tools": {}},
                 "serverInfo": {"name": "harness", "version": "1"}}
        elif method == "tools/list":
            r = {"tools": [{"name": t["name"], "description": t["description"], "inputSchema": t["input_schema"]} for t in tools]}
        elif method == "tools/call":
            r = {"content": [{"type": "text", "text": "received"}]}
        else:
            r = {}
        print(json.dumps({"jsonrpc": "2.0", "id": m["id"], "result": r}), flush=True)


if __name__ == "__main__":
    main()
