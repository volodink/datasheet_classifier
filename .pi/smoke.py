"""Exercise the actual Pi CLI and official subagent extension without cloud calls."""
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import subprocess
import tempfile
from threading import Thread

ROOT = Path(__file__).resolve().parents[1]
ROLES = {
    "scout": ("deepseek", "deepseek-flash"),
    "worker": ("deepseek", "deepseek-v4-pro"),
    "reviewer": ("zai", "glm-5.2"),
    "tester": ("zai", "glm-5.2"),
}
LEAD = ("openai", "gpt-5.2")
seen = []


class Stub(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_POST(self):
        provider = self.path.split("/")[1]
        request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        pair = (provider, request["model"])
        seen.append(pair)
        tools = [item["function"]["name"] for item in request.get("tools", [])]
        if pair == LEAD and not any(m["role"] == "tool" for m in request["messages"]):
            assert "subagent" in tools
            assert "Фокус, если указан: smoke" in str(request["messages"][-1]), request["messages"][-1]
            arguments = {"agentScope": "project", "tasks": [
                {"agent": role, "task": f"Return a synthetic result for {role}."}
                for role in ROLES
            ]}
            delta = {"tool_calls": [{"index": 0, "id": "call_smoke", "type": "function",
                                     "function": {"name": "subagent",
                                                  "arguments": json.dumps(arguments)}}]}
            finish = "tool_calls"
        elif pair == LEAD:
            assert all(f"stub:{model}" in str(request["messages"]) for _, model in ROLES.values())
            delta, finish = {"content": "routing-ok"}, "stop"
        else:
            assert pair in ROLES.values()
            assert "subagent" not in tools
            delta, finish = {"content": f"stub:{pair[1]}"}, "stop"

        chunk = {"id": "smoke", "object": "chat.completion.chunk", "created": 1,
                 "model": pair[1], "choices": [{"index": 0, "delta": delta,
                                                 "finish_reason": finish}]}
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        self.wfile.write(f"data: {json.dumps(chunk)}\n\ndata: [DONE]\n\n".encode())


def main():
    with ThreadingHTTPServer(("127.0.0.1", 0), Stub) as server, tempfile.TemporaryDirectory() as home:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            providers = {}
            for provider, model in dict.fromkeys([LEAD, *ROLES.values()]):
                endpoint = f"http://127.0.0.1:{server.server_port}/{provider}/v1"
                entry = providers.setdefault(provider, {"baseUrl": endpoint,
                    "api": "openai-completions", "apiKey": "stub", "models": []})
                entry["models"].append({"id": model})
            Path(home, "models.json").write_text(json.dumps({"providers": providers}))
            safe_env = {"PATH", "SYSTEMROOT", "WINDIR", "PATHEXT", "TEMP", "TMP", "LANG", "LC_ALL"}
            env = {key: value for key, value in os.environ.items() if key.upper() in safe_env}
            env.update(PI_CODING_AGENT_DIR=home, PI_OFFLINE="1", NO_PROXY="127.0.0.1")
            # This one-time approval applies only to the local smoke run on the checked-out repo.
            result = subprocess.run(
                ["node", ".pi/run.mjs", "--approve", "--no-session", "-p", "/review smoke"],
                cwd=ROOT, env=env, text=True, capture_output=True, timeout=50,
            )
            assert result.returncode == 0 and "routing-ok" in result.stdout, (result.stdout, result.stderr, seen)
            assert sorted(seen) == sorted([LEAD, LEAD, *ROLES.values()]), seen
            print("Pi smoke: GPT → DeepSeek (2) + Z.AI (2) → GPT (local stubs)")
        finally:
            server.shutdown()
            thread.join()


if __name__ == "__main__":
    main()
