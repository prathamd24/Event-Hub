"""
utils/metrics.py
----------------
Zero-dependency rolling 5-minute p95 latency tracker per route.
Logs a structured WARNING if a route's p95 stays above the threshold
(default 500 ms) once enough samples are collected.

Note: for full distributed tracing across DB and external services,
OpenTelemetry SDK + an exporter backend (Grafana Tempo / Honeycomb / Sentry)
should be added as a separate package/service change.
"""

import math
import os
import time
from collections import deque
from threading import Lock


WINDOW_SECONDS = 300  # 5 minutes
MAX_SAMPLES_PER_ROUTE = 500
ALERT_THRESHOLD_MS = float(os.environ.get("P95_ALERT_THRESHOLD_MS", "500"))
MIN_SAMPLES_FOR_ALERT = 5


class _LatencyTracker:
    def __init__(self):
        self._lock = Lock()
        self._samples: dict[str, deque[tuple[float, float]]] = {}
        self._last_alert: dict[str, float] = {}

    def record(self, route: str, duration_ms: float) -> None:
        now = time.monotonic()
        cutoff = now - WINDOW_SECONDS
        should_alert = False
        p95 = 0.0
        with self._lock:
            q = self._samples.get(route)
            if q is None:
                q = deque(maxlen=MAX_SAMPLES_PER_ROUTE)
                self._samples[route] = q
            while q and q[0][0] < cutoff:
                q.popleft()
            q.append((now, duration_ms))
            if len(q) >= MIN_SAMPLES_FOR_ALERT:
                p95 = self._percentile([d for _, d in q], 95)
                if p95 > ALERT_THRESHOLD_MS and (now - self._last_alert.get(route, 0)) > WINDOW_SECONDS:
                    self._last_alert[route] = now
                    should_alert = True

        if should_alert:
            from utils.logging_utils import logger
            logger.warning(
                "p95_latency_alert",
                route=route,
                p95_ms=round(p95, 2),
                threshold_ms=ALERT_THRESHOLD_MS,
                window_seconds=WINDOW_SECONDS,
            )

    @staticmethod
    def _percentile(values: list[float], pct: int) -> float:
        if not values:
            return 0.0
        s = sorted(values)
        idx = max(0, min(len(s) - 1, math.ceil((pct / 100.0) * len(s)) - 1))
        return s[idx]

    def snapshot(self) -> dict:
        now = time.monotonic()
        cutoff = now - WINDOW_SECONDS
        routes = {}
        alerts = []
        with self._lock:
            for route, q in list(self._samples.items()):
                while q and q[0][0] < cutoff:
                    q.popleft()
                if not q:
                    continue
                vals = [d for _, d in q]
                p50 = round(self._percentile(vals, 50), 2)
                p95 = round(self._percentile(vals, 95), 2)
                routes[route] = {
                    "count": len(vals),
                    "p50Ms": p50,
                    "p95Ms": p95,
                    "maxMs": round(max(vals), 2),
                }
                if len(vals) >= MIN_SAMPLES_FOR_ALERT and p95 > ALERT_THRESHOLD_MS:
                    alerts.append({"route": route, "p95Ms": p95, "thresholdMs": ALERT_THRESHOLD_MS})
        return {
            "windowSeconds": WINDOW_SECONDS,
            "thresholdMs": ALERT_THRESHOLD_MS,
            "routes": routes,
            "alerts": alerts,
        }

    def reset(self) -> None:
        with self._lock:
            self._samples.clear()
            self._last_alert.clear()


latency_tracker = _LatencyTracker()
