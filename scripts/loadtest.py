#!/usr/bin/env python3
"""A small, dependency-free HTTP load generator for Level 5.

Purpose: make your alarms fire ON PURPOSE and then find the cause in the logs.
ONLY aim it at your own endpoints. Hard limits: 300 s, 100 concurrent workers.

Examples:
  # steady read load on the public list endpoint
  python3 scripts/loadtest.py https://api.<domain>/events --duration 30 --concurrency 20

  # provoke 404s (feeds a 4xx alarm / a metric filter) mixed with normal traffic
  python3 scripts/loadtest.py https://api.<domain>/events https://api.<domain>/events/e-nope -d 30 -c 10
"""

import argparse
import itertools
import statistics
import threading
import time
import urllib.error
import urllib.request
from collections import Counter


def worker(urls, deadline, results, lock):
    cycle = itertools.cycle(urls)
    while time.monotonic() < deadline:
        url = next(cycle)
        start = time.monotonic()
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"user-agent": "ce-loadtest"}), timeout=10) as r:
                code = r.status
                r.read()
        except urllib.error.HTTPError as exc:
            code = exc.code
        except Exception as exc:  # timeouts, DNS, connection resets
            code = type(exc).__name__
        elapsed = (time.monotonic() - start) * 1000
        with lock:
            results.append((code, elapsed))


def percentile(sorted_values, p):
    return sorted_values[min(len(sorted_values) - 1, int(len(sorted_values) * p))]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("urls", nargs="+", help="one or more URLs, used round-robin")
    ap.add_argument("-d", "--duration", type=int, default=30, help="seconds (max 300)")
    ap.add_argument("-c", "--concurrency", type=int, default=10, help="parallel workers (max 100)")
    args = ap.parse_args()
    if not (1 <= args.duration <= 300 and 1 <= args.concurrency <= 100):
        ap.error("duration must be 1-300 s and concurrency 1-100")

    results, lock = [], threading.Lock()
    deadline = time.monotonic() + args.duration
    started = time.monotonic()
    threads = [threading.Thread(target=worker, args=(args.urls, deadline, results, lock)) for _ in range(args.concurrency)]
    print(f"{args.concurrency} workers for {args.duration}s against {len(args.urls)} URL(s) ...")
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    wall = time.monotonic() - started

    if not results:
        print("no requests completed")
        return 1
    codes = Counter(code for code, _ in results)
    lat = sorted(ms for _, ms in results)
    print(f"requests: {len(results)}  ({len(results) / wall:.1f}/s)")
    print("status codes:", dict(sorted(codes.items(), key=lambda kv: str(kv[0]))))
    print(f"latency ms: mean {statistics.mean(lat):.0f}  p50 {percentile(lat, .5):.0f}  p95 {percentile(lat, .95):.0f}  p99 {percentile(lat, .99):.0f}  max {lat[-1]:.0f}")
    print("Note the start/end time (UTC) above in your report, then look for that window in CloudWatch.")
    print("window:", time.strftime("%H:%M:%S", time.gmtime(time.time() - wall)), "->", time.strftime("%H:%M:%S", time.gmtime()), "UTC")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
