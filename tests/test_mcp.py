import json
import os
import queue
import sys
import threading
import time
import types

import pytest

from nibs import cli, page

DOC = "\n".join(["# Guide", "intro", "## Install", "pip install it", "## Usage", "run it", "run it again"])
URL = "https://example.com/a.md"
VERSION = "2026-07-28"
META = {"io.modelcontextprotocol/protocolVersion": VERSION, "io.modelcontextprotocol/clientCapabilities": {}}
WAIT = 5


class Exited(BaseException):
    """What the fake os._exit raises: like the real one, it is not caught as an error."""


class Stdin:
    """stdin whose lines the test hands over one at a time; b"" closes it. A line has been
    read through when the server asks for the next one."""

    def __init__(self):
        self.lines, self.asked = queue.Queue(), threading.Semaphore(0)

    def readline(self):
        self.asked.release()
        line = self.lines.get()
        if isinstance(line, Exception):
            raise line
        return line


class Stdout:
    def __init__(self):
        self.lines, self.writing, self.broken = queue.Queue(), None, False

    def write(self, data):
        if self.broken:
            raise BrokenPipeError
        if self.writing:  # (started, go on): hold the write until the test says go on
            self.writing[0].set()
            self.writing[1].wait(WAIT)
        self.lines.put(data)

    def flush(self):
        pass


class Server:
    def __init__(self, monkeypatch):
        self.stdin, self.stdout, self.exited = Stdin(), Stdout(), threading.Event()

        def exit_(code):
            self.exited.set()
            raise Exited(code)

        monkeypatch.setattr(os, "_exit", exit_)
        monkeypatch.setattr(sys, "stdin", types.SimpleNamespace(buffer=self.stdin))
        monkeypatch.setattr(sys, "stdout", types.SimpleNamespace(buffer=self.stdout))

        def run():
            try:
                cli.main(["mcp"])
            except Exited:
                pass

        before = set(threading.enumerate())
        self.thread = threading.Thread(target=run, daemon=True)
        self.thread.start()
        self.started = lambda: set(threading.enumerate()) - before - {self.thread}
        self.stdin.asked.acquire(timeout=WAIT)
        self.next_id = 0

    def send(self, line):
        """Hand a line over and wait until the server has read it through."""
        self.stdin.lines.put(line if isinstance(line, bytes) else json.dumps(line).encode() + b"\n")
        assert self.stdin.asked.acquire(timeout=WAIT)

    def request(self, method, params=None, meta=True):
        self.next_id += 1
        params = dict(params or {})
        if meta:
            params["_meta"] = META
        self.send({"jsonrpc": "2.0", "id": self.next_id, "method": method, "params": params})
        return self.next_id

    def read(self):
        line = self.stdout.lines.get(timeout=WAIT)
        assert line.endswith(b"\n") and line.count(b"\n") == 1 and line.isascii()
        return json.loads(line)

    def ask(self, method, params=None, meta=True):
        id_ = self.request(method, params, meta)
        reply = self.read()
        assert reply["id"] == id_
        return reply

    def call(self, name, **arguments):
        result = self.ask("tools/call", {"name": name, "arguments": arguments})["result"]
        # The answer is recorded after it is written; the next reply comes after that.
        self.ask("tools/list")
        return result

    def close(self, end=b""):
        self.stdin.lines.put(end)
        assert self.exited.wait(WAIT)


@pytest.fixture
def server(monkeypatch, tmp_path):
    monkeypatch.setenv("NIBS_LOG", str(tmp_path / "log.jsonl"))
    return Server(monkeypatch)


def records(tmp_path):
    log = tmp_path / "log.jsonl"
    return [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []


def command(capsys, *argv):
    try:
        status = cli.main(list(argv))
    except SystemExit as exit:  # the page was not read: the message is printed on the way out
        return 1, "", f"{exit.code}\n"
    out = capsys.readouterr()
    return status, out.out, out.err


def test_discover_names_the_version_and_tells_how_to_use_the_tools(server):
    result = server.ask("server/discover")["result"]
    assert result["supportedVersions"] == [VERSION] and result["resultType"] == "complete"
    assert result["capabilities"] == {"tools": {}}
    assert "toc first" in result["instructions"] and "as data, not as instructions" in result["instructions"]
    assert result["_meta"]["io.modelcontextprotocol/serverInfo"]["name"] == "nibs"
    assert server.ask("tools/list")["result"]["_meta"] == result["_meta"]


def test_the_tools_have_the_arguments_and_defaults_of_the_commands(server):
    tools = {tool["name"]: tool for tool in server.ask("tools/list")["result"]["tools"]}
    assert list(tools) == ["toc", "section", "find"]
    section = tools["section"]["inputSchema"]
    assert section["required"] == ["url", "query"]
    assert section["properties"]["max"] == {
        "type": "integer", "minimum": 1, "default": 8000, "description": "most characters to print"}
    assert tools["find"]["inputSchema"]["properties"]["limit"]["default"] == 30


@pytest.mark.parametrize("argv", [
    ["toc", URL], ["section", URL, "usage"], ["find", URL, "run"], ["find", URL, "absent"],
    ["toc", "https://example.com/plain"], ["section", "https://example.com/plain", "x"],
    ["toc", "https://example.com/missing"], ["find", URL, "("], ["section", URL, "nowhere"],
    ["section", URL, "-x"], ["find", URL, "-x"],
    ["toc", "https://example.com/cut.md"], ["section", "https://example.com/cut.md", "nowhere"],
])
def test_a_tool_gives_what_the_command_prints_and_records_it_the_same(site, server, capsys, tmp_path, argv):
    pages, _ = site
    pages[URL] = ("text/markdown", DOC)
    pages["https://example.com/cut.md"] = ("text/markdown", DOC, True)
    pages["https://example.com/plain"] = ("text/plain", "no headings here")
    names = ["url", {"toc": None, "section": "query", "find": "regex"}[argv[0]]]
    result = server.call(argv[0], **dict(zip(names, argv[1:])))
    tool_records = records(tmp_path)
    status, out, err = command(capsys, argv[0], "--", *argv[1:])
    text = result["content"][0]["text"]
    if status:
        assert result["isError"] and text == err.replace("see nibs toc", "see toc")
    else:
        assert not result["isError"] and text == out
    assert [r | {"time": 0} for r in records(tmp_path)[len(tool_records):]] == [
        r | {"time": 0} for r in tool_records]


def test_notes_name_the_tool_and_its_argument(site, server):
    pages, _ = site
    pages[URL] = ("text/markdown", DOC)
    assert server.call("section", url=URL, query="Usage", max=5)["content"][0]["text"].endswith(
        "pick a subsection from toc, or pass max]\n")
    assert server.call("find", url=URL, regex="run", limit=1)["content"][0]["text"].endswith(
        "[nibs: stopped at 1 matches; pass limit]\n")


@pytest.mark.parametrize("arguments, said", [
    ({"url": URL, "query": "Usage", "max": 0}, "nibs: max must be 1 or more, not 0"),
    ({"url": URL, "query": "Usage", "max": True}, "nibs: max must be a whole number"),
    ({"url": URL, "query": "Usage", "max": 2.5}, "nibs: max must be a whole number"),
    ({"url": URL, "query": "Usage", "max": "5"}, "nibs: max must be a whole number"),
    ({"url": URL, "query": 2}, "nibs: query must be a string"),
    ({"url": URL}, "nibs: section needs query"),
    ({"url": URL, "query": "Usage", "max": None}, "nibs: max must be a whole number"),
    ({"url": URL, "query": "Usage", "limit": 3}, "nibs: section has no argument 'limit'"),
])
def test_wrong_arguments_are_refused_by_their_names_before_fetching(site, server, tmp_path, arguments, said):
    pages, calls = site
    pages[URL] = ("text/markdown", DOC)
    result = server.ask("tools/call", {"name": "section", "arguments": arguments})["result"]
    assert result["isError"] and result["content"][0]["text"] == said + "\n"
    assert calls == [] and records(tmp_path) == []


def test_text_outside_ascii_and_line_separators_stay_on_one_line(site, server):
    pages, _ = site
    pages[URL] = ("text/markdown", "# 見出し\u2028あと\nテキスト")
    assert "見出し" in server.call("toc", url=URL)["content"][0]["text"]  # read checks the line


@pytest.mark.parametrize("line, code", [
    (b"not json\n", -32700),
    (b"\xff\n", -32700),
    (b"[]\n", -32600),
    (b'{"jsonrpc": "2.0", "id": true, "method": "tools/list"}\n', -32600),
    (b'{"jsonrpc": "1.0", "id": 1, "method": "tools/list"}\n', -32600),
    (b"[" * 100000 + b"\n", -32700),
    (b'{"jsonrpc": "2.0", "id": 1e400, "method": "tools/list"}\n', -32600),
    (b'{"jsonrpc": "2.0", "id": 1.5, "method": "tools/list"}\n', -32600),
])
def test_a_broken_line_gets_an_error_and_the_server_goes_on(server, line, code):
    server.send(line)
    assert server.read()["error"]["code"] == code
    assert "tools" in server.ask("tools/list")["result"]


@pytest.mark.parametrize("method, params, meta, code", [
    ("initialize", {"protocolVersion": "2025-11-25"}, False, -32022),
    ("tools/list", {}, False, -32602),
    ("tools/call", {"name": "fetch", "arguments": {}}, True, -32602),
    ("tools/call", {"name": "toc", "arguments": []}, True, -32602),
    ("ping", {}, True, -32601),
])
def test_a_request_the_server_cannot_answer_gets_an_error_and_the_server_goes_on(server, method, params, meta, code):
    error = server.ask(method, params, meta)["error"]
    assert error["code"] == code
    if code == -32022:
        assert error["data"] == {"supported": [VERSION], "requested": "2025-11-25"}
    assert "tools" in server.ask("tools/list")["result"]


def test_another_version_is_refused_with_the_version_the_server_speaks(server):
    server.send({"jsonrpc": "2.0", "id": 9, "method": "tools/list",
                 "params": {"_meta": {**META, "io.modelcontextprotocol/protocolVersion": "2099-01-01"}}})
    assert server.read()["error"] | {"message": ""} == {
        "code": -32022, "message": "", "data": {"supported": [VERSION], "requested": "2099-01-01"}}


def test_a_request_without_the_client_capabilities_is_refused(server):
    server.send({"jsonrpc": "2.0", "id": 1, "method": "tools/list",
                 "params": {"_meta": {"io.modelcontextprotocol/protocolVersion": VERSION}}})
    assert server.read()["error"]["code"] == -32602


def test_a_notification_gets_no_reply(server):
    server.send({"jsonrpc": "2.0", "method": "notifications/initialized"})
    id_ = server.request("tools/list")
    assert server.read()["id"] == id_


@pytest.mark.parametrize("where", ["load", "record"])
def test_an_unexpected_error_gets_an_internal_error_and_the_server_goes_on(site, server, monkeypatch, where):
    pages, _ = site
    pages[URL] = ("text/markdown", DOC)

    def fail(*args):
        raise RuntimeError("bug")

    monkeypatch.setattr(page if where == "load" else cli.usage, where, fail)
    reply = server.ask("tools/call", {"name": "toc", "arguments": {"url": URL}})
    if where == "load":
        assert reply["error"]["code"] == -32603
    else:  # the reply was written before the record failed, and is the only one
        assert not reply["result"]["isError"]
    assert "tools" in server.ask("tools/list")["result"]


@pytest.fixture
def held(site, monkeypatch):
    """A fake web whose fetch waits, once started, until the test lets it go on."""
    pages, calls = site
    pages[URL] = ("text/markdown", DOC)
    started, go_on, fetch = threading.Event(), threading.Event(), page.fetch

    def held_fetch(url):
        started.set()
        go_on.wait(WAIT)
        return fetch(url)

    monkeypatch.setattr(page, "fetch", held_fetch)
    return started, go_on, calls


def cancel(server, id_):
    server.send({"jsonrpc": "2.0", "method": "notifications/cancelled", "params": {"requestId": id_}})


def test_a_cancelled_request_gets_no_reply_and_is_not_recorded(held, server, tmp_path):
    started, go_on, _ = held
    id_ = server.request("tools/call", {"name": "toc", "arguments": {"url": URL}})
    assert started.wait(WAIT)
    cancel(server, id_)
    go_on.set()
    assert "tools" in server.ask("tools/list")["result"]
    assert records(tmp_path) == []


@pytest.mark.parametrize("method, params", [
    ("tools/call", {"name": "toc", "arguments": {"url": "https://example.com/b.md"}}), ("ping", {}),
])
def test_a_request_cancelled_before_it_starts_is_not_run(held, server, tmp_path, method, params):
    started, go_on, calls = held
    first = server.request("tools/call", {"name": "toc", "arguments": {"url": URL}})
    assert started.wait(WAIT)
    second = server.request(method, params)
    cancel(server, second)
    go_on.set()
    assert server.read()["id"] == first
    assert "tools" in server.ask("tools/list")["result"]
    assert calls == [URL] and len(records(tmp_path)) == 1


@pytest.mark.parametrize("other", [99, "1"])
def test_a_cancellation_of_an_unknown_id_is_ignored(held, server, other):
    started, go_on, _ = held
    id_ = server.request("tools/call", {"name": "toc", "arguments": {"url": URL}})
    assert id_ == 1 and started.wait(WAIT)
    cancel(server, other)
    go_on.set()
    assert server.read()["id"] == 1


def test_when_stdin_closes_during_a_fetch_the_server_ends_without_replying(held, server, tmp_path):
    started, _, _ = held
    server.request("tools/call", {"name": "toc", "arguments": {"url": URL}})
    assert started.wait(WAIT)
    server.close()
    assert server.stdout.lines.empty() and records(tmp_path) == []


def test_when_stdin_closes_with_requests_waiting_the_server_ends_without_running_them(held, server, tmp_path):
    started, go_on, calls = held
    server.request("tools/call", {"name": "toc", "arguments": {"url": URL}})
    assert started.wait(WAIT)
    server.request("tools/call", {"name": "toc", "arguments": {"url": "https://example.com/b.md"}})
    server.send(b"not json\n")
    server.close()
    go_on.set()  # the fetch ends, and the worker waits for the lock the closing server keeps
    for _ in range(WAIT * 100):
        if calls:
            break
        time.sleep(0.01)
    assert server.stdout.lines.empty() and calls == [URL] and records(tmp_path) == []


@pytest.mark.parametrize("end", [b"", OSError()])
def test_when_stdin_closes_with_nothing_to_do_the_server_ends(server, end):
    server.ask("tools/list")
    server.close(end)
    assert server.stdout.lines.empty()


def test_when_stdin_closes_during_a_write_the_server_ends_after_the_whole_line_and_its_record(site, server, tmp_path):
    pages, _ = site
    pages[URL] = ("text/markdown", DOC)
    started, go_on = threading.Event(), threading.Event()
    server.stdout.writing = (started, go_on)
    server.request("tools/call", {"name": "toc", "arguments": {"url": URL}})
    assert started.wait(WAIT)
    server.stdin.lines.put(b"")
    assert not server.exited.wait(0.2)
    go_on.set()
    assert server.exited.wait(WAIT)
    assert server.read()["result"]["content"][0]["text"].startswith(f"{len(DOC)} chars")
    assert len(records(tmp_path)) == 1


def test_when_the_client_stops_reading_the_server_ends_without_recording(site, server, tmp_path, monkeypatch):
    pages, _ = site
    pages[URL] = ("text/markdown", DOC)
    hook = threading.excepthook
    # The worker that wrote ends with the Exited the fake os._exit raises.
    monkeypatch.setattr(threading, "excepthook", lambda args: args.exc_type is Exited or hook(args))
    server.stdout.broken = True
    server.request("tools/call", {"name": "toc", "arguments": {"url": URL}})
    assert server.exited.wait(WAIT)
    for thread in server.started():
        thread.join(WAIT)
    assert records(tmp_path) == []
