# Measured benchmark summary

These values come from summary.csv, not estimates. Times exclude initialization, final gather and file I/O. See hardware.json for machine details.

| Grid | Best mode | Ranks | Median seconds | Speed-up | Efficiency |
|---|---|---:|---:|---:|---:|
| 256×256 | blocking | 2 | 0.011409 | 1.663 | 83.2% |
| 512×512 | nonblocking | 4 | 0.035891 | 1.966 | 49.1% |
| 1024×1024 | blocking | 4 | 0.198038 | 1.368 | 34.2% |

## Blocking versus nonblocking (largest grid)

| Ranks | Blocking seconds | Nonblocking seconds | Faster |
|---:|---:|---:|---|
| 1 | 0.331562 | 0.292940 | nonblocking |
| 2 | 0.281494 | 0.214758 | nonblocking |
| 4 | 0.198038 | 0.280355 | blocking |
| 8 | 0.282025 | 0.229971 | nonblocking |

Interpret these observations with the CPU quota/core count, time breakdown, MPI progress and memory limits. A faster nonblocking run alone does not prove communication overlap. Review before final submission.
