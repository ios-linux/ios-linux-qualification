"""Measure fresh native observations through the same authenticated API."""

from statistics import median
from time import monotonic


def label_present(record, label):
    if isinstance(record, dict):
        return any(label_present(value, label) for value in record.values())
    if isinstance(record, list):
        return any(label_present(item, label) for item in record)
    return record == label


def benchmark_observations(ui, expected_label):
    samples = []
    wall_start = monotonic()
    for _ in range(15):
        request_start = monotonic()
        observed = ui.inspect(force_refresh=True)
        samples.append(monotonic() - request_start)
        if not label_present(observed, expected_label):
            raise RuntimeError(f"A fresh native observation missed {expected_label!r}")
    elapsed = monotonic() - wall_start
    return {
        "forced_observation_seconds": [round(sample, 4) for sample in samples],
        "median_forced_observation_seconds": round(median(samples), 4),
        "slowest_forced_observation_seconds": round(max(samples), 4),
        "verified_observations_per_second": round(len(samples) / elapsed, 3),
    }
