#!/usr/bin/env python3
"""
Queue-scaling test client: submits variable-length sleep tasks to a serverless
endpoint and reports queue/dispatch/latency stats.

Usage:
    python client.py --endpoint my-sleep-endpoint --tasks 12 --min-seconds 5 --max-seconds 60 \
        --autoscaler-url http://localhost:8080
"""

import argparse
import asyncio
import random
import time
from dataclasses import dataclass
from typing import Optional

import vastai


@dataclass
class TaskResult:
    task_num: int
    seconds: float
    success: bool
    submitted_at: float
    finished_at: float
    error: Optional[str] = None

    @property
    def total(self) -> float:
        return self.finished_at - self.submitted_at

    @property
    def overhead(self) -> float:
        return self.total - self.seconds


async def run_task(endpoint, task_num: int, seconds: float, timeout: float) -> TaskResult:
    submitted_at = time.time()
    try:
        resp = await endpoint.request(
            "/sleep", {"seconds": seconds}, cost=100, timeout=timeout,
        )
        inner = resp.get("response", resp) if isinstance(resp, dict) else {}
        ok = isinstance(inner, dict) and abs(inner.get("slept", -1) - seconds) < 0.01
        r = TaskResult(task_num, seconds, ok, submitted_at, time.time(),
                       None if ok else f"unexpected response: {resp!r}"[:200])
    except Exception as e:
        r = TaskResult(task_num, seconds, False, submitted_at, time.time(), f"{type(e).__name__}: {e}"[:200])
    state = "ok" if r.success else f"FAIL {r.error}"
    print(f"  [task {task_num:3d}] sleep={seconds:5.1f}s total={r.total:6.1f}s overhead={r.overhead:6.1f}s {state}")
    return r


async def main(args) -> None:
    random.seed(args.seed)
    durations = [random.uniform(args.min_seconds, args.max_seconds) for _ in range(args.tasks)]
    print(f"Submitting {args.tasks} sleep tasks ({args.min_seconds}-{args.max_seconds}s) "
          f"at {args.rate}/s to {args.endpoint!r}")

    sl_kwargs = {}
    if args.autoscaler_url:
        sl_kwargs["autoscaler_url"] = args.autoscaler_url
    if args.instance:
        sl_kwargs["instance"] = args.instance

    async with vastai.Serverless(**sl_kwargs) as client:
        endpoint = await client.get_endpoint(args.endpoint)
        tasks = []
        for i, seconds in enumerate(durations):
            tasks.append(asyncio.create_task(run_task(endpoint, i, seconds, args.timeout)))
            if args.rate > 0:
                await asyncio.sleep(1.0 / args.rate)
        results = await asyncio.gather(*tasks)

    ok = [r for r in results if r.success]
    bad = [r for r in results if not r.success]
    print()
    print(f"done: {len(ok)}/{len(results)} succeeded")
    if ok:
        overheads = sorted(r.overhead for r in ok)
        totals = [r.total for r in ok]
        print(f"queue+dispatch overhead: min={overheads[0]:.1f}s "
              f"median={overheads[len(overheads)//2]:.1f}s max={overheads[-1]:.1f}s")
        print(f"total wall: min={min(totals):.1f}s max={max(totals):.1f}s")
    for r in bad:
        print(f"  FAILED task {r.task_num}: {r.error}")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Sleep-task queue-scaling test client")
    p.add_argument("--endpoint", required=True)
    p.add_argument("--tasks", type=int, default=12)
    p.add_argument("--min-seconds", type=float, default=5.0)
    p.add_argument("--max-seconds", type=float, default=60.0)
    p.add_argument("--rate", type=float, default=2.0, help="submissions per second (0 = all at once)")
    p.add_argument("--timeout", type=float, default=1800.0)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--autoscaler-url", help="e.g. http://localhost:8080 for a local autoscaler")
    p.add_argument("--instance", help="autoscaler instance alias instead of an explicit URL")
    p.add_argument("--debug", action="store_true")
    args = p.parse_args()
    asyncio.run(main(args))
