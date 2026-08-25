#!/usr/bin/env python3
"""
Sleep-task model server: simulates variable-length tasks for autoscaler
queue-scaling tests. A "task" is just an async sleep whose duration comes
from the request payload.

Endpoints (POST, JSON):
  /sleep  {"seconds": <float>} -> sleeps that long, returns timing info
  /health                      -> 200 ok
"""

from __future__ import annotations

import asyncio
import time

from aiohttp import web

MAX_SLEEP_SECONDS = 3600.0


async def handle_sleep(request: web.Request) -> web.Response:
    try:
        payload = await request.json()
    except Exception:
        payload = {}
    if isinstance(payload, dict) and isinstance(payload.get("payload"), dict):
        payload = payload["payload"]

    seconds = float(payload.get("seconds", 1.0))
    seconds = max(0.0, min(seconds, MAX_SLEEP_SECONDS))

    started_at = time.time()
    await asyncio.sleep(seconds)
    finished_at = time.time()

    return web.json_response({
        "slept": seconds,
        "started_at": started_at,
        "finished_at": finished_at,
        "elapsed": finished_at - started_at,
    })


async def handle_health(request: web.Request) -> web.Response:
    return web.json_response({"ok": True})


def main() -> None:
    app = web.Application()
    app.router.add_post("/sleep", handle_sleep)
    app.router.add_get("/health", handle_health)
    app.router.add_post("/health", handle_health)

    print("Model Server Running", flush=True)
    web.run_app(app, host="127.0.0.1", port=8080, print=None)


if __name__ == "__main__":
    main()
