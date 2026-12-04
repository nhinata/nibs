"""An MCP server over stdio, for the one protocol version in VERSION.

serve reads JSON-RPC messages, one per line, from a byte stream and writes the replies to
another. What the tools are and do, and every text in the replies, come from the caller
(cli.mcp). The main thread reads; one worker thread answers the requests one at a time and
is the only one that writes.

One lock covers, together: marking a request cancelled, checking the mark before starting a
request, checking it again and then writing the reply and recording the answer, and ending
the process when stdin closes. So a reply is never cut short, an answer written is always
recorded, and nothing is written for a request after its cancellation was read. (A reply
is whole only while the client reads: a write the client never reads holds the lock.)
"""

import json
import os
import queue
import threading

VERSION = "2026-07-28"
META = "io.modelcontextprotocol/"
# The tools stay the same while the server runs, but a client may cache across runs and
# versions of nibs, so it is told not to.
TTL_MS = 0


def serve(stdin, stdout, *, info, instructions, tools, call, deliver, texts):
    """Answer requests from stdin until it closes, then end the process.

    tools: the tool definitions for tools/list. call(name, arguments): the answer to a
    tools/call, with status, out, err. deliver(answer, write): hands the answer over with
    write(out, err) and records it. texts: the error messages, by kind."""
    about = {"_meta": {META + "serverInfo": info}}  # on every result
    lock = threading.Lock()
    pending, cancelled = set(), set()  # keys of requests read and not yet answered; of those cancelled
    requests = queue.Queue()

    def send(message):
        line = json.dumps({"jsonrpc": "2.0", **message}, ensure_ascii=True, separators=(",", ":")) + "\n"
        try:
            stdout.write(line.encode("ascii"))
            stdout.flush()
        except OSError:
            os._exit(0)  # The client closed its end; no reply can reach it.

    def build_error(code, message, data=None):
        return {"error": {"code": code, "message": message, **({"data": data} if data is not None else {})}}

    def refuse_version(requested):
        return build_error(-32022, texts["version"],
                     {"supported": [VERSION], "requested": requested if isinstance(requested, str) else ""})

    def handle(message):
        """The reply to a request: a dict with result or error, or the answer of a tool."""
        params = message.get("params", {})
        if not isinstance(params, dict):
            return build_error(-32602, texts["params"])
        method = message["method"]
        if method == "initialize":
            # A client of an earlier version, which starts with initialize; tell it the version this server speaks.
            return refuse_version(params.get("protocolVersion"))
        meta = params.get("_meta")
        meta = meta if isinstance(meta, dict) else {}
        version = meta.get(META + "protocolVersion")
        if not isinstance(version, str) or not isinstance(meta.get(META + "clientCapabilities"), dict):
            return build_error(-32602, texts["meta"])
        if version != VERSION:
            return refuse_version(version)
        cache = {"ttlMs": TTL_MS, "cacheScope": "public"}
        if method == "server/discover":
            return {"result": {"resultType": "complete", "supportedVersions": [VERSION], "capabilities": {"tools": {}},
                               "instructions": instructions, **cache}}
        if method == "tools/list":
            return {"result": {"resultType": "complete", "tools": tools, **cache}}
        if method == "tools/call":
            name, arguments = params.get("name"), params.get("arguments", {})
            if not isinstance(name, str) or not isinstance(arguments, dict):
                return build_error(-32602, texts["call_params"])
            if name not in {tool["name"] for tool in tools}:
                return build_error(-32602, texts["unknown_tool"].format(name))
            return call(name, arguments)
        return build_error(-32601, texts["method"].format(method))

    def forget(key):
        pending.discard(key)
        cancelled.discard(key)

    def work():
        while True:
            key, id_, message = requests.get()
            with lock:
                if key in cancelled:
                    forget(key)
                    continue
            if isinstance(message, dict) and "method" in message:
                try:
                    reply = handle(message)
                except Exception:
                    reply = build_error(-32603, texts["internal"])
            else:
                reply = message  # an error the main thread found in the line
            head = {} if id_ is None else {"id": id_}
            sent = []

            def write(out, err, answer=reply):
                text = err if answer.status else out
                send({**head, "result": {"resultType": "complete", "content": [{"type": "text", "text": text}],
                                         "isError": bool(answer.status), **about}})
                sent.append(True)

            with lock:
                if key in cancelled:
                    forget(key)
                    continue
                forget(key)
                try:
                    if isinstance(reply, dict):
                        send({**head, **reply} if "error" in reply else {**head, "result": {**reply["result"], **about}})
                    else:
                        deliver(reply, write)
                except Exception:
                    if not sent:  # a request is answered once, so not after its reply was written
                        send({**head, **build_error(-32603, texts["internal"])})

    def read(line):
        try:
            message = json.loads(line.decode("utf-8"))
        except (ValueError, RecursionError):  # not UTF-8, or not JSON; or JSON nested too deep to read
            requests.put((None, None, build_error(-32700, texts["parse"])))
            return
        id_ = message.get("id") if isinstance(message, dict) else None
        if not is_id(id_):
            id_ = None
        if (not isinstance(message, dict) or message.get("jsonrpc") != "2.0"
                or not isinstance(message.get("method"), str) or ("id" in message and id_ is None)):
            requests.put((None, id_, build_error(-32600, texts["request"])))
            return
        if "id" not in message:  # a notification, which gets no reply
            params = message.get("params")
            if message["method"] == "notifications/cancelled" and isinstance(params, dict):
                cancel = params.get("requestId")
                if is_id(cancel):
                    with lock:
                        if make_key(cancel) in pending:  # others are unknown or answered: ignored
                            cancelled.add(make_key(cancel))
            return
        key = make_key(id_)
        with lock:
            pending.add(key)
        requests.put((key, id_, message))

    threading.Thread(target=work, daemon=True).start()
    while True:
        try:
            line = stdin.readline()
        except OSError:
            break
        if not line:
            break
        try:
            read(line)
        except Exception:
            requests.put((None, None, build_error(-32603, texts["internal"])))
    # stdin closed: finish a reply being written, drop the rest, and end at once. sys.exit
    # would wait to flush stdout, which never ends while a write is stuck on a client that
    # does not read. The lock is not released, so the worker starts nothing more.
    lock.acquire()
    os._exit(0)


def is_id(value):
    return isinstance(value, (str, int)) and not isinstance(value, bool)


def make_key(id_):
    """1 and "1" are different requests."""
    return (type(id_) is str, id_)
