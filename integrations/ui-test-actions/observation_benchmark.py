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
    x86sim_stages = []
    wall_start = monotonic()
    for _ in range(15):
        request_start = monotonic()
        observed = ui.inspect(force_refresh=True)
        samples.append(monotonic() - request_start)
        if not label_present(observed, expected_label):
            raise RuntimeError(f"A fresh native observation missed {expected_label!r}")
        performance = observed.get("result", {}).get("performance", {})
        if performance.get("engine") == "x86sim_ax":
            x86sim_stages.append({
                "api_roundtrip_ms": round(samples[-1] * 1000, 2),
                "backend_total_ms": performance.get("total_ms"),
                "cli_and_parse_ms": performance.get("x86sim_cli_and_parse_ms"),
                "x86sim_reported_ms": performance.get("x86sim_reported_ms"),
            })
    elapsed = monotonic() - wall_start
    result = {
        "forced_observation_seconds": [round(sample, 4) for sample in samples],
        "median_forced_observation_seconds": round(median(samples), 4),
        "slowest_forced_observation_seconds": round(max(samples), 4),
        "verified_observations_per_second": round(len(samples) / elapsed, 3),
    }
    if x86sim_stages:
        result["x86sim_snapshot_stage_ms"] = x86sim_stages
    return result
