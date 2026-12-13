"""The command in the API skill is run against a stand-in for Logseq."""

import http.server
import json
import os
import re
import shutil
import subprocess
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent


@pytest.mark.skipif(not shutil.which("curl") or not shutil.which("bash"), reason="needs curl and bash")
def test_the_api_command_sends_token_and_body():
    """Run the command from the skill against a stand-in for Logseq on a free local port."""
    got = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            got.update(path=self.path, token=self.headers["Authorization"], body=json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"[]")

        def log_message(self, *args):
            pass

    server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    command = re.search(r"^```\n(printf .*?)^```", (ROOT / "skills/logseq-http-api/SKILL.md").read_text("utf-8"), flags=re.S | re.M)[1]
    command = command.replace("127.0.0.1:12315", f"127.0.0.1:{server.server_port}")
    env = {**os.environ, "LOGSEQ_API_TOKEN": "not-a-real-token", "no_proxy": "127.0.0.1"}
    result = subprocess.run(["bash", "-c", command], capture_output=True, text=True, env=env, timeout=30, check=False)
    server.shutdown()
    server.server_close()
    assert (result.returncode, result.stdout) == (0, "[]"), result.stderr
    assert got == {"path": "/api", "token": "Bearer not-a-real-token", "body": {"method": "logseq.DB.q", "args": ["(task TODO DOING)"]}}


def test_api_skill_is_careful():
    text = (ROOT / "skills/logseq-http-api/SKILL.md").read_text("utf-8")
    assert "Ask before every write" in text and "$LOGSEQ_API_TOKEN" in text
    assert not re.search(r"-H ['\"]Authorization", text), "the token must not be an argument of a command"
