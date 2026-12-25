"""A small MCP client for the tests. Standard library only."""
import json
import os
import queue
import re
import signal
import subprocess
import threading


class Gone(Exception):
    """The server closed its output."""


class Client:
    def __init__(self, exe, project, out=None, crash=None):
        args = [exe, "serve", str(project)] + ([str(out)] if out else [])
        if crash:
            args.append("--crash=" + crash)
        self.p = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.lines = queue.Queue()
        self.log = []
        self.pids = []
        self.running = threading.Condition()
        self.next_id = 0
        self.threads = [threading.Thread(target=t, daemon=True) for t in (self._out, self._err)]
        for t in self.threads:
            t.start()

    def _out(self):
        for line in self.p.stdout:
            self.lines.put(line)
        self.lines.put(None)

    def _err(self):
        for line in self.p.stderr:
            text = line.decode("utf-8", "replace").rstrip()
            self.log.append(text)
            m = re.search(r"engine running, process (\d+)", text)
            if m:
                with self.running:
                    self.pids.append(int(m.group(1)))
                    self.running.notify_all()

    def engine_pid(self, starts=1, timeout=60):
        """The current engine's process id, waiting until it has been started `starts` times."""
        with self.running:
            if not self.running.wait_for(lambda: len(self.pids) >= starts, timeout):
                raise TimeoutError("the engine did not start: " + "\n".join(self.log[-5:]))
            return self.pids[-1]

    def kill_engine(self):
        os.kill(self.engine_pid(), signal.SIGTERM)  # on Windows this ends the process at once

    def send_raw(self, data):
        self.p.stdin.write(data)
        self.p.stdin.flush()

    def read(self, timeout=60):
        line = self.lines.get(timeout=timeout)
        if line is None:
            raise Gone("\n".join(self.log[-5:]))
        return json.loads(line.decode("utf-8"))

    def send(self, method, params=None):
        self.next_id += 1
        msg = {"jsonrpc": "2.0", "id": self.next_id, "method": method}
        if params is not None:
            msg["params"] = params
        self.send_raw(json.dumps(msg).encode() + b"\n")
        return self.next_id

    def request(self, method, params=None):
        want = self.send(method, params)
        got = self.read()
        assert got["id"] == want, got
        return got

    def tool(self, name, **args):
        """Calls a tool. Returns (failed, reply)."""
        r = self.request("tools/call", {"name": name, "arguments": args})
        return self.unpack(r)

    @staticmethod
    def unpack(r):
        assert "result" in r, r
        body = r["result"]
        assert json.loads(body["content"][0]["text"]) == body["structuredContent"]
        return body["isError"], body["structuredContent"]

    def ok(self, name, **args):
        failed, reply = self.tool(name, **args)
        assert not failed, reply
        return reply

    def bad(self, code, name, **args):
        failed, reply = self.tool(name, **args)
        assert failed and reply["error"]["code"] == code, (code, reply)
        return reply["error"]

    def run(self, *ops, **args):
        return self.ok("run", ops=list(ops), **args)

    def close(self):
        """Ends the session the normal way and returns the exit code."""
        self.p.stdin.close()
        code = self.p.wait(30)
        for t in self.threads:
            t.join(30)
        return code

    def kill_all(self):
        """Ends both processes, as when the computer's session is closed."""
        self.p.kill()
        try:
            os.kill(self.pids[-1], signal.SIGTERM)
        except OSError:
            pass
        self.p.wait(30)
