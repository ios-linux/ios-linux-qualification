# Capacity and cost observations

GitHub documents no usage charges for standard GitHub-hosted runners in public repositories. These runs used standard labels. Production costs depend on the private repository's runner category, included quota, actual usage and organization billing terms. [GitHub-hosted runner reference](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)

| Recorded image | Logical CPU count | RAM bytes |
| --- | ---: | ---: |
| Ubuntu x86-64 20261129.29.1 | 4 | 16,464,269,312 |
| Ubuntu ARM64 20261129.199.1 | 4 | 16,715,808,768 |
| macOS ARM64 20261130.0572.1 | 3 | 7,516,192,768 |

These values come from the runner inventory artifacts and describe the images observed in these runs. The [stage data](../../evidence/results/smoke-timings.csv) measures individual fixture operations. These intervals do not include all job setup, checkout, artifact transfer, retries or queueing, and the Ubuntu and macOS smoke workloads exercise different capabilities. Any migration estimate must use equivalent private and public workloads and record queue duration, job occupancy, retries, runner usage and storage separately.

[Runner inventory](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47240235768)
