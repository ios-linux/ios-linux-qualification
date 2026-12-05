#!/usr/bin/env python3
"""Single-job, deterministic HTTP/SSE fixture. Standard library only and no outbound calls."""

import argparse
from collections import Counter
from hmac import compare_digest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import ipaddress
import json
import os
import ssl
from threading import Event, Lock
from urllib.parse import urlsplit

MODEL = "fixture-chat"
TRANSCRIBE = "fixture-transcribe"
CANARY = "fixture-key-kira"
MEMORY = "Kira fixture prefers paper notebooks"
PLAN = {"retrieveMemory": False, "memoryQueries": [], "t3Machines": [], "enableCalendar": False}
TOOLS = {
    "KIRA-QA-MEMORY": ("memory_save", {
        "type": "preference", "subject": "user", "predicate": "notebook",
        "value": "paper", "display": MEMORY,
    }),
    "KIRA-QA-AGENT": ("t3_status", {}),
    "KIRA-QA-CALC": ("calculator", {"expression": "6*7"}),
}
CASES = (
    "KIRA-QA-STREAM", "KIRA-QA-RETRY", "KIRA-QA-DROP", "KIRA-QA-KILL",
    *TOOLS,
)


class Fixture(ThreadingHTTPServer):
    def __init__(self, address):
        super().__init__(address, Handler)
        self.counts = Counter()
        self.lock = Lock()
        self.stream_release = Event()
        self.kill_release = Event()
        self.reconnected = set()

    def record(self, key):
        with self.lock:
            self.counts[key] += 1
            return self.counts[key]


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_args):
        # No request bodies, headers, addresses or raw paths in workflow logs.
        pass

    def send_json(self, value, status=200):
        data = json.dumps(value, separators=(",", ":")).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        if status == 429:
            self.send_header("Retry-After", "0")
        self.end_headers()
        self.wfile.write(data)

    def error(self, status, kind):
        self.send_json({"error": {"type": kind, "code": kind, "message": kind}}, status)

    def runner_request(self):
        peer = ipaddress.ip_address(self.client_address[0])
        if not (peer.is_loopback or self.client_address[0] == self.server.server_address[0]):
            return False
        header = self.headers.get("Authorization", "").encode()
        return compare_digest(header, b"Bearer " + self.server.control_token)

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/health":
            self.send_json({"ready": True})
        elif path == "/fixture/state" and self.runner_request():
            with self.server.lock:
                state = dict(self.server.counts)
            self.send_json(state)
        elif path == "/v1/models" or path == "/key/v1/models":
            if self.authorized(path):
                self.server.record("models")
                self.send_json({"object": "list", "data": [
                    {"id": model, "object": "model", "display_name": model, "type": "model"}
                    for model in (MODEL, TRANSCRIBE)
                ]})
        else:
            self.error(404, "fixture_route_not_found")

    def authorized(self, path):
        if not path.startswith("/key/"):
            return True
        if self.headers.get("Authorization") != "Bearer " + CANARY:
            self.server.record("auth.rejected")
            self.error(401, "invalid_api_key")
            return False
        self.server.record("auth.accepted")
        return True

    def do_POST(self):
        path = urlsplit(self.path).path
        reconnect = {"/fixture/reconnect-retry": "KIRA-QA-RETRY",
                     "/fixture/reconnect-drop": "KIRA-QA-DROP"}
        if path in reconnect:
            if not self.runner_request():
                self.error(403, "runner_only")
                return
            with self.server.lock:
                case = reconnect[path]
                self.server.reconnected.add(case)
                self.server.counts[case + ".reconnected"] = self.server.counts[case]
                baseline = self.server.counts[case]
            self.send_json({"attempts_before_reconnect": baseline})
            return
        if path in ("/fixture/release", "/fixture/release-kill"):
            if not self.runner_request():
                self.error(403, "runner_only")
                return
            gate = self.server.stream_release if path.endswith("/release") else self.server.kill_release
            gate.set()
            self.send_json({"released": True})
            return
        if not self.authorized(path):
            return
        path = path.removeprefix("/key")
        if path not in {
            "/v1/chat/completions", "/v1/embeddings", "/v1/audio/transcriptions",
            "/v1/responses", "/v1/messages", "/v1/realtime/client_secrets",
        }:
            self.error(404, "fixture_route_not_found")
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 16 * 1024 * 1024:
                self.error(413, "fixture_body_size")
                return
            raw = self.rfile.read(length)
            if path.endswith("/transcriptions"):
                if not self.headers.get("Content-Type", "").startswith("multipart/form-data") or b"RIFF" not in raw:
                    self.error(400, "expected_multipart_wav")
                    return
                self.server.record("transcription.wav")
                self.send_json({"text": "Kira fixture audio transcript"})
                return
            body = json.loads(raw)
            if not isinstance(body, dict):
                raise ValueError
            if path.endswith("/embeddings"):
                fields = body.get("input", "")
                fields = fields if isinstance(fields, list) else [fields]
                self.send_json({"object": "list", "data": [
                    {"object": "embedding", "index": i, "embedding": [1.0, 0.0, 0.0]}
                    for i, _ in enumerate(fields)
                ], "usage": {"prompt_tokens": 1, "total_tokens": 1}})
            elif path.endswith("/client_secrets"):
                self.server.record("realtime.probe")
                self.error(503, "fixture_realtime_probe")
            else:
                self.chat(path, body)
        except (BrokenPipeError, ConnectionResetError):
            return  # Intentional when the acceptance case terminates the app mid-stream.
        except (ValueError, TypeError, AttributeError, UnicodeDecodeError):
            self.error(400, "invalid_fixture_body")

    def start_sse(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True

    def event(self, data, name=None):
        payload = data if isinstance(data, str) else json.dumps(data, separators=(",", ":"))
        if name:
            self.wfile.write(f"event: {name}\n".encode())
        self.wfile.write(f"data: {payload}\n\n".encode())
        self.wfile.flush()

    @staticmethod
    def schema(body):
        response_format = body.get("response_format") or {}
        return (response_format.get("json_schema") or {}).get("name")

    def chat(self, path, body):
        if path != "/v1/chat/completions":
            self.reference_dialect(path)
            return
        schema = self.schema(body)
        if schema == "memory_extraction":
            self.server.record("memory.extraction")
            self.reply(body, json.dumps({"candidates": []}))
            return
        if schema == "retrieval_plan":
            self.server.record("retrieval.plan")
            self.reply(body, json.dumps(PLAN))
            return
        messages = body.get("messages", [])
        user = next((item for item in reversed(messages) if item.get("role") == "user"), {})
        user_text = json.dumps(user.get("content", ""))
        case = next((marker for marker in CASES if marker in user_text), "chat")
        if messages and messages[-1].get("role") == "tool" and case in TOOLS:
            name, _ = TOOLS[case]
            tool = messages[-1]
            # Only publish receipt counts. A tool error cannot pass the semantic assertions.
            self.server.record(case + ".tool_result")
            content = json.dumps(tool.get("content", ""))
            if name == "calculator" and "42" not in content:
                self.reply(body, "Fixture calculator result mismatch")
            else:
                self.reply(body, f"Fixture received {name} result")
            return
        with self.server.lock:
            self.server.counts[case] += 1
            online = case in self.server.reconnected
        if case in ("KIRA-QA-RETRY", "KIRA-QA-DROP") and not online:
            if case == "KIRA-QA-DROP":
                self.start_sse()
                self.chunk({"content": "Fixture interrupted prefix"})
                self.server.record(case + ".dropped")
                # Deliberately no terminal finish_reason / [DONE].
            else:
                self.server.record(case + ".unavailable")
                self.error(503, "overloaded_error")
        elif case in ("KIRA-QA-RETRY", "KIRA-QA-DROP"):
            self.reply(body, f"Fixture complete {case}")
            self.server.record(case + ".completed")
        elif case in ("KIRA-QA-STREAM", "KIRA-QA-KILL"):
            gate = self.server.stream_release if case.endswith("STREAM") else self.server.kill_release
            self.start_sse()
            self.chunk({"role": "assistant", "content": f"Fixture {case} first"})
            self.server.record(case + ".partial")
            if gate.wait(50):
                self.chunk({"content": " and final"})
                self.finish()
                self.server.record(case + ".finished")
        elif case in TOOLS:
            name, args = TOOLS[case]
            advertised = {tool.get("function", {}).get("name") for tool in body.get("tools", [])}
            if name not in advertised:
                self.server.record(case + ".tool_missing")
                self.reply(body, f"Fixture tool unavailable {name}")
                return
            arguments = json.dumps(args, separators=(",", ":"))
            split = len(arguments) // 2
            self.start_sse()
            self.chunk({"tool_calls": [{"index": 0, "id": "call_fixture", "type": "function",
                                        "function": {"name": name, "arguments": arguments[:split]}}]})
            self.chunk({"tool_calls": [{"index": 0, "function": {"arguments": arguments[split:]}}]})
            self.finish("tool_calls")
        else:
            self.reply(body, f"Fixture complete {case}")

    def chunk(self, delta, finish=None):
        self.event({"id": "chatcmpl-fixture", "object": "chat.completion.chunk", "model": MODEL,
                    "choices": [{"index": 0, "delta": delta, "finish_reason": finish}]})

    def finish(self, reason="stop"):
        self.chunk({}, reason)
        self.event({"choices": [], "usage": {"prompt_tokens": 2, "completion_tokens": 2, "total_tokens": 4}})
        self.event("[DONE]")

    def reply(self, body, text):
        if not body.get("stream"):
            self.send_json({"id": "chatcmpl-fixture", "object": "chat.completion", "model": MODEL,
                            "choices": [{"index": 0, "message": {"role": "assistant", "content": text},
                                         "finish_reason": "stop"}]})
            return
        self.start_sse()
        self.chunk({"role": "assistant", "content": text})
        self.finish()

    def reference_dialect(self, path):
        # For source-level endpoint injection on hosted CI. The release UI pins those origins.
        self.start_sse()
        if path.endswith("/responses"):
            self.event({"type": "response.output_text.delta", "delta": "Fixture Responses reply"})
            self.event({"type": "response.completed", "response": {"id": "resp_fixture",
                        "status": "completed", "usage": {"input_tokens": 2, "output_tokens": 2}}})
        else:
            for name, payload in (
                ("message_start", {"message": {"id": "msg_fixture", "usage": {"input_tokens": 2}}}),
                ("content_block_start", {"index": 0, "content_block": {"type": "text", "text": ""}}),
                ("content_block_delta", {"index": 0, "delta": {"type": "text_delta", "text": "Fixture Messages reply"}}),
                ("content_block_stop", {"index": 0}),
                ("message_delta", {"delta": {"stop_reason": "end_turn"}, "usage": {"output_tokens": 2}}),
                ("message_stop", {}),
            ):
                self.event({"type": name, **payload}, name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bind", default="127.0.0.1",
                        help="Loopback or a dedicated guest-reachable private IPv4 address")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--cert")
    parser.add_argument("--key")
    args = parser.parse_args()
    address = ipaddress.IPv4Address(args.bind)
    if address.is_unspecified or not (address.is_loopback or address.is_private) or address.is_multicast:
        parser.error("--bind must select a specific private IPv4 or loopback")
    if bool(args.cert) != bool(args.key):
        parser.error("--cert and --key must be supplied together")
    token = os.environ.get("KIRA_FIXTURE_TOKEN", "").encode()
    if len(token) < 24:
        parser.error("KIRA_FIXTURE_TOKEN must contain at least 24 bytes")
    with Fixture((args.bind, args.port)) as server:
        server.control_token = token
        if args.cert:
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            context.load_cert_chain(args.cert, args.key)
            server.socket = context.wrap_socket(server.socket, server_side=True)
        server.serve_forever()


if __name__ == "__main__":
    main()
