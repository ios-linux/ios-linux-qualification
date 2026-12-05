"""Cadence calculations shared by the hosted runner and its evidence report."""

import csv
import statistics


def summary(timestamps, callback_reference=False):
    intervals = [(b - a) * 1000 for a, b in zip(timestamps, timestamps[1:]) if b > a]
    if len(intervals) < 2:
        raise ValueError("Too few timing intervals")
    ordered = sorted(intervals)
    def percentile(q):
        return ordered[max(0, int(q * len(ordered) + .999999) - 1)]
    windows = {}
    for t in timestamps:
        second = int(t - timestamps[0])
        windows[second] = windows.get(second, 0) + 1
    # Omit the last partial window, but retain empty complete seconds.
    rates = [windows.get(second, 0) for second in range(max(windows))]
    if not rates:
        raise ValueError("Timing series spans less than one complete second")
    result = dict(samples=len(timestamps), span_seconds=timestamps[-1] - timestamps[0],
                average_events_per_second=1000 / statistics.mean(intervals),
                median_one_second_rate=statistics.median(rates), min_one_second_rate=min(rates),
                max_one_second_rate=max(rates), p50_ms=percentile(.5), p95_ms=percentile(.95),
                p99_ms=percentile(.99),
                interval_over_25_ms_count=sum(ms > 25 for ms in intervals), interval_over_25_ms_pct=100 * sum(ms > 25 for ms in intervals) / len(intervals))
    if callback_reference:
        periods = sum(max(1, round(ms * 60 / 1000)) for ms in intervals)
        result["estimated_missed_60hz_callback_opportunities_pct"] = 100 * (periods - len(intervals)) / periods
    return result


def read_series(path, key, scale=1):
    with path.open() as f:
        return [float(r[key]) / scale for r in csv.DictReader(f) if r.get(key)]
