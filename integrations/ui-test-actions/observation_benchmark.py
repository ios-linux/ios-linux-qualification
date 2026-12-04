"""Measure fresh native observations through the same authenticated API."""

import json
from statistics import median
from time import monotonic, perf_counter_ns


def label_present(record, label):
    if isinstance(record, dict):
        return any(label_present(value, label) for value in record.values())
    if isinstance(record, list):
        return any(label_present(item, label) for item in record)
    return record == label


def benchmark_loaded_label(observation, label):
    nodes = observation["result"]["nodes"]
    samples = []
    for _ in range(100):
        started = perf_counter_ns()
        target = next(node for node in nodes if node.get("label") == label)
        samples.append(perf_counter_ns() - started)
        if not target.get("bounds"):
            raise RuntimeError(f"The native record for {label!r} had no bounds")
    return {
        "loaded_tree_lookup": "Exact label scan in the native tree already returned to the client",
        "loaded_tree_lookup_node_count": len(nodes),
        "loaded_tree_lookup_samples": len(samples),
        "loaded_tree_lookup_p50_ms": round(median(samples) / 1_000_000, 6),
    }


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


def benchmark_taps(ui, observation, wait_for_count, output):
    nodes = observation["result"]["nodes"]
    centers = set()
    for node in nodes:
        if node.get("accessibility_id") == "qualification-increment" and node.get("visible"):
            bounds = node["bounds"]
            centers.add((round(bounds["x"] + bounds["width"] / 2),
                         round(bounds["y"] + bounds["height"] / 2)))
    (x, y), = centers
    point = {"x": x, "y": y}
    samples = []
    count = 1
    for _ in range(5):
        for method in ("selector", "coordinates"):
            started = monotonic()
            if method == "selector":
                ui.click(selector={"label": "Increment"}, settle="off")
            else:
                ui.action("pointer.click", {**point, "settle": "off"})
            responded = monotonic()
            count += 1
            wait_for_count(ui, count)
            samples.append({
                "method": method,
                "observed_count": count,
                "response_seconds": round(responded - started, 6),
                "observed_state_seconds": round(monotonic() - started, 6),
            })
            output.write_text(json.dumps(samples, indent=2) + "\n")
