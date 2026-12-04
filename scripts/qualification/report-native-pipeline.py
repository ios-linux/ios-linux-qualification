"""Measure hosted workflow intervals for the verified native UIKit cohort."""

import json
import math
import os
from datetime import datetime
from functools import lru_cache
from html import escape
from pathlib import Path
from statistics import median
import subprocess
import sys


@lru_cache
def github(path):
    repository = os.environ["GITHUB_REPOSITORY"]
    return json.loads(subprocess.check_output(["gh", "api", f"repos/{repository}/actions/{path}"], text=True))


def seconds(first, last):
    return int((datetime.fromisoformat(last) - datetime.fromisoformat(first)).total_seconds())


def job_record(platform, sample, success):
    run_id = sample["run"]
    workflow = github(f"runs/{run_id}")
    slot = sample.get("slot")
    name = "reference" if platform == "macos" else "runtime" if slot is None else f"runtime (runner {slot})"
    job, = (item for item in github(f"runs/{run_id}/jobs?per_page=100")["jobs"] if item["name"] == name)
    expected = "success" if success else "failure"
    if job["conclusion"] != expected:
        raise RuntimeError(f"{run_id} {name}: {job['conclusion']!r}, expected {expected!r}")
    steps = [step for step in job["steps"] if step["started_at"] and step["completed_at"] and step["conclusion"] != "skipped"]
    labels = ("Run the same UIKit source", "Exercise the patched ui-test-actions session")
    workload, = (step for step in steps if step["name"].startswith(labels))
    if success and (workload["conclusion"] != "success" or len(sample["forced_observation_seconds"]) != 15):
        raise RuntimeError(f"{run_id} {name} lacks the matched native workload")
    duration = seconds(job["started_at"], job["completed_at"])
    result = {
        "run": workflow["html_url"], "job": job["html_url"], "name": name,
        "artifact": sample["artifact"], "revision": workflow["head_sha"],
        "verdict": job["conclusion"],
        "workflow_creation_to_job_start_seconds": seconds(workflow["created_at"], job["started_at"]),
        "workflow_creation_to_workload_step_end_seconds": seconds(workflow["created_at"], workload["completed_at"]),
        "workflow_creation_to_job_end_seconds": seconds(workflow["created_at"], job["completed_at"]),
        "job_occupancy_seconds": duration, "rounded_job_minutes": math.ceil(duration / 60),
        "steps": [{"number": step["number"], "name": step["name"], "conclusion": step["conclusion"],
                   "seconds": seconds(step["started_at"], step["completed_at"])} for step in steps],
    }
    if success:
        result["verified_native_observations"] = len(sample["forced_observation_seconds"])
    else:
        result["failure_stage"] = sample["stage"]
        result["failure_message"] = sample["message"]
    return result


def summarize(success, failed):
    return {
        "attempted_jobs": len(success) + len(failed), "successful_jobs": len(success),
        "median_success_queue_seconds": median(item["workflow_creation_to_job_start_seconds"] for item in success),
        "median_success_elapsed_seconds": median(item["workflow_creation_to_job_end_seconds"] for item in success),
        "median_success_occupancy_seconds": median(item["job_occupancy_seconds"] for item in success),
        "success_rounded_job_minutes": sum(item["rounded_job_minutes"] for item in success),
        "failure_rounded_job_minutes": sum(item["rounded_job_minutes"] for item in failed),
    }


def chart(results, destination):
    summaries = {platform: values["summary"] for platform, values in results.items()}
    metrics = {
        "median_success_queue_seconds": "Queue to assigned job",
        "median_success_elapsed_seconds": "Workflow creation to completed job",
        "median_success_occupancy_seconds": "Assigned job occupancy",
    }
    lines = []
    for metric, label in metrics.items():
        values = [summaries[platform][metric] for platform in ("ubuntu", "macos")]
        maximum = max(1, *values)
        names = ("Ubuntu x86-64", "macOS ARM64")
        bars = "".join(f'<li><span>{name}</span><meter min="0" max="{maximum}" value="{value}"></meter>'
                       f'<strong>{value:g} s</strong></li>' for name, value in zip(names, values))
        lines.append(f"<h2>{escape(label)}</h2><ul>{bars}</ul>")
    destination.write_text("""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Hosted iOS native pipeline timing</title>
<style>body{font:1rem/1.6 system-ui;max-width:55rem;margin:4rem auto;padding:0 1.5rem}h1{line-height:1.1}
h2{font-size:1.12rem;margin-top:2rem}ul{padding:0}li{display:grid;grid-template-columns:8rem 1fr 6rem;
gap:.8rem;align-items:center;margin:.4rem 0}meter{width:100%;height:1.1rem;accent-color:#126e53}</style>
<h1>Hosted iOS native pipeline timing</h1><p>Medians from five verified jobs per host. Each chart row has its own scale.
The Ubuntu jobs include runtime download and SDK receipt. Prior component preparation is recorded separately.
The Apple cohort had two additional failed jobs during client setup.</p>""" + "\n".join(lines) + "\n</html>\n")


source = Path("evidence/results/ios-27-2-repeated-native-runtime-timing.json")
cohort = json.loads(source.read_text())
results = {}
for platform in ("ubuntu", "macos"):
    attempts = cohort[platform]
    passed = [job_record(platform, sample, True) for sample in attempts["sessions"]]
    failed = [job_record(platform, sample, False) for sample in attempts.get("failed_attempts", [])]
    results[platform] = {"summary": summarize(passed, failed), "successful_jobs": passed, "failed_jobs": failed}

destination = Path(sys.argv[1])
destination.mkdir(parents=True, exist_ok=True)
record = {"workload": cohort["workload"], "cohort_source": str(source), "analysis_run": os.environ["GITHUB_RUN_ID"],
          "scope": "Observed dispatch and job windows from the recorded fixture cohort. The job windows exclude prior private preparation.",
          "platforms": results}
(destination / "native-pipeline.json").write_text(json.dumps(record, indent=2) + "\n")
chart(results, destination / "native-pipeline.html")
print(json.dumps({platform: values["summary"] for platform, values in results.items()}, indent=2))
