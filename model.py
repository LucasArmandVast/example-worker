#!/usr/bin/env python3
"""
Sleep-task model server for sim-vs-reality tests.

POST /sleep {"tokens": N, "mode": "ok"|"fail"|"fatal"}
  SLEEP_MODE=fifo  : one queue served at SLEEP_PERF tokens/s (the autoscaler sim's worker model)
  SLEEP_MODE=batch : every running request advances one token per step of SLEEP_T0_MS + SLEEP_K_MS * running,
                     at most SLEEP_MAX_SEQS running, the rest wait in arrival order (vLLM-like)
"""

from __future__ import annotations

import asyncio
import os
import time
from collections import deque
from pathlib import Path

from aiohttp import web

FATAL_TOKEN_FILE = Path("/tmp/as2840_fatal_token")
MODE = os.environ.get("SLEEP_MODE", "fifo")
PERF = float(os.environ.get("SLEEP_PERF", "250"))
T0 = float(os.environ.get("SLEEP_T0_MS", "35")) / 1000.0
K = float(os.environ.get("SLEEP_K_MS", "0.66")) / 1000.0
MAX_SEQS = int(os.environ.get("SLEEP_MAX_SEQS", "90"))
MAX_TOKENS = 100000


class Fifo:
    def __init__(self):
        self.next_free = 0.0

    async def run(self, tokens):
        now = time.monotonic()
        start = max(now, self.next_free)
        self.next_free = start + tokens / PERF
        await asyncio.sleep(self.next_free - now)
        return start - now


class Batch:
    def __init__(self):
        self.running = {}
        self.waiting = deque()
        self.wake = asyncio.Event()
        self.task = None

    async def run(self, tokens):
        if self.task is None:
            self.task = asyncio.create_task(self.loop())
        done = asyncio.get_running_loop().create_future()
        entry = [tokens, done, time.monotonic(), None]
        self.waiting.append(entry)
        self.wake.set()
        await done
        return entry[3] - entry[2]

    async def loop(self):
        while True:
            while len(self.running) < MAX_SEQS and self.waiting:
                entry = self.waiting.popleft()
                entry[3] = time.monotonic()
                self.running[id(entry)] = entry
            if not self.running:
                self.wake.clear()
                await self.wake.wait()
                continue
            await asyncio.sleep(T0 + K * len(self.running))
            for key, entry in list(self.running.items()):
                entry[0] -= 1
                if entry[0] <= 0:
                    del self.running[key]
                    if not entry[1].done():
                        entry[1].set_result(None)


ENGINE = Fifo() if MODE == "fifo" else Batch()


async def handle_sleep(request: web.Request) -> web.Response:
    try:
        payload = await request.json()
    except Exception:
        payload = {}
    if isinstance(payload, dict) and isinstance(payload.get("payload"), dict):
        payload = payload["payload"]
    try:
        tokens = int(payload.get("tokens", 256))
    except (TypeError, ValueError):
        return web.json_response({"error": "tokens must be an integer"}, status=400)
    tokens = max(1, min(tokens, MAX_TOKENS))
    mode = payload.get("mode", "ok")

    started_at = time.time()
    queued = await ENGINE.run(tokens)
    finished_at = time.time()

    if mode == "fail":
        request.transport.abort()
        return web.Response(status=500)
    if mode == "fatal":
        token = FATAL_TOKEN_FILE.read_text().strip() if FATAL_TOKEN_FILE.exists() else ""
        print(f"AS2840_FATAL_MODEL_ERROR {token}", flush=True)

    return web.json_response({"tokens": tokens, "engine": MODE, "queued": queued,
                              "started_at": started_at, "finished_at": finished_at,
                              "elapsed": finished_at - started_at})


async def handle_health(request: web.Request) -> web.Response:
    return web.json_response({"ok": True})


def main() -> None:
    app = web.Application()
    app.router.add_post("/sleep", handle_sleep)
    app.router.add_get("/health", handle_health)
    app.router.add_post("/health", handle_health)
    print(f"Model Server Running engine={MODE} perf={PERF} t0={T0} k={K} max_seqs={MAX_SEQS}", flush=True)
    web.run_app(app, host="127.0.0.1", port=8080, print=None)


if __name__ == "__main__":
    main()
