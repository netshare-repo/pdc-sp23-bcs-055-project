# Epidemic Spread on a City Grid — Distributed Simulation with MPI

**CSC-334 | Parallel and Distributed Computing | Final Lab Project 4**  
COMSATS University Islamabad · Department of Computer Science

This project implements a reproducible educational SIR cellular simulation in C++17: a serial baseline, an MPI blocking halo exchange, and an MPI nonblocking version that computes interior rows during communication. All three share the same deterministic update rule. The browser dashboard is optional and displays actual exported data; it is not a real-world epidemic forecast.

## 1. Start here (your existing WSL Ubuntu + VS Code)

1. Extract the ZIP into a normal folder (not inside the ZIP). Open the **Epidemic-MPI** folder in VS Code.
2. Press `Ctrl+Shift+P` → **WSL: Reopen Folder in WSL**. Open the integrated terminal (`Ctrl+\``).
3. Build and run:

```bash
make
python3 scripts/test_serial.py
python3 scripts/demo.py
```

The included `results/serial_demo/dashboard.html` opens directly in your browser even before building. After the demo runs, open `results/demo/dashboard.html` (in Windows Explorer, navigate to the extracted folder, then double-click it). That dashboard uses the actual nonblocking MPI run. Its slider changes the displayed statistics, not the final map.

If needed, install dependencies (you already installed the compilers in Lab 3):

```bash
sudo apt update
sudo apt install -y build-essential openmpi-bin libopenmpi-dev python3 python3-matplotlib
```

If you use a virtual environment instead of Ubuntu's system Python for charts: `python3 -m venv .venv` (install `python3-venv` if needed), `source .venv/bin/activate`, then `pip install -r requirements.txt`.

The scripts default to `mpiexec --oversubscribe` for your OpenMPI setup. For MPICH or another launcher, set `export MPIEXEC='mpiexec'` or use `--launcher 'mpiexec'` in the scripts. Oversubscription may slow the program down; disclose it in the report. If your OpenMPI supports `--oversubscribe` but its version command prints missing-help-file errors, a successful `mpiexec --oversubscribe -n 4 /bin/hostname` is a more useful smoke test. Do not run MPI as root on your own machine.

## 2. Individual commands

```bash
# Compile all three executables; only serial does not require MPI.
make
# Same seed, same grid and same simulation parameters across the versions.
./bin/serial --rows 19 --cols 23 --steps 21 --interval 1 --out results/manual_serial
mpiexec --oversubscribe -n 4 ./bin/mpi_blocking --rows 19 --cols 23 --steps 21 --interval 1 --out results/manual_blocking
mpiexec --oversubscribe -n 4 ./bin/mpi_nonblocking --rows 19 --cols 23 --steps 21 --interval 1 --out results/manual_nonblocking
cmp results/manual_serial/final_grid.csv results/manual_blocking/final_grid.csv
cmp results/manual_serial/final_grid.csv results/manual_nonblocking/final_grid.csv
cmp results/manual_serial/statistics.csv results/manual_blocking/statistics.csv
cmp results/manual_serial/statistics.csv results/manual_nonblocking/statistics.csv
```

`cmp` exits successfully without printing anything when files are identical. The terminal also prints the final S/I/R counts, checksum and a machine-readable `RESULT` row. Each output directory contains `statistics.csv`, `final_grid.csv`, and `metadata.txt`. Only rank 0 writes files. The serial reference records every time step; MPI records step 0, multiples of `--interval`, and the final step. To compare entire CSVs manually, use interval 1; the verifier handles sampled statistics for other intervals.

### Options shared by all executables

| Option | Default | Meaning |
|---|---:|---|
| `--rows`, `--cols` | 1000, 1000 | Grid dimensions; rows must be at least the MPI rank count |
| `--steps` | 100 | Number of simulation steps; zero allowed |
| `--seed` | 42 | Unsigned 64-bit deterministic seed |
| `--infection` | 25 | Infection probability per infected neighbor, integer percent |
| `--initial` | 1 | Initial infection probability per cell, integer percent |
| `--recovery` | 7 | Number of infectious steps |
| `--interval` | 5 | MPI statistics interval k |
| `--out` | none | Directory for final grid, metadata and statistics (optional) |

The initial percentage is a probability, not a guaranteed exact count. For very small demonstrations use `--initial 10`. No periodic wrap-around: missing outer neighbors are noninfectious. Infection age `1..recovery` means infected; `0` means susceptible; `-1` means recovered. New infections cannot transmit until the next step. A recovered cell stays recovered. The program rejects more ranks than rows and oversized grids instead of mishandling zero-row ranks.

## 3. Correctness tests (required)

```bash
python3 scripts/test_serial.py
python3 scripts/verify.py
```

The first script uses an independent scalar Python implementation, comparing every final cell (including infection age) and the S/I/R counts at every step for nine cases. The second tests 7 scenarios × 2 MPI modes × 4 rank counts (1, 2, 4, 8) = **56 exact MPI comparisons**. It checks final-grid bytes, checksum and all sampled statistics, plus conservation and monotonic S/R counts. Cases include uneven splits (19×23), one row per rank, one column, zero initial infection, all infected, and zero steps. A failure aborts rather than reporting a pass. After successful completion, `results/verification.json` is the evidence file.

## 4. Benchmark and charts (required)

```bash
python3 scripts/benchmark.py
python3 scripts/plot_results.py
```

The default benchmark measures both MPI modes with 1, 2, 4, 8 ranks, 3 strong-scaling grids (256², 512², 1024²), weak scaling (128×512 cells per rank), and k=1,5,10 statistics intervals at 4 ranks. Each configuration runs 5 times, checks its checksum and counts against serial and reports median wall time. The serial baseline is run at the same grid size for each scaling comparison. Use `--steps 30 --sizes 128,256,512` for a shorter exploratory benchmark; keep all required ranks and five repetitions for final evidence. Run the full default benchmark on an idle machine for your report.

Outputs: `results/benchmark/raw.csv`, `summary.csv`, `hardware.json`, `COMPLETE.txt`. The plot script creates speed-up and efficiency versus worker count and problem size, weak time and weak efficiency, critical-rank time breakdown, statistics-frequency graph, and `charts/measured_summary.md`. It refuses to plot an incomplete benchmark. The generated summary is a starting point; interpret your actual results in the final design note. For a one-command workflow: `bash run_project.sh all`.

### What is measured?

`total_s` is the simulation loop wall time on the slowest MPI rank; the baseline uses the corresponding serial loop. Initialization, initial counting, file output, checksum, process launch, and final gather are excluded in both. Gather is measured separately (`gather_s`, maximum across ranks). Serial still records every step as required; both versions count cells in the update, while MPI only reduces at k. `halo_s` includes blocking exchange or nonblocking posting/waiting; it does not measure hidden network time. `stats_s` includes sampled collectives and recording. `compute_s` includes cell updates and buffer swap. For the stacked chart, components are from the slowest rank of the middle-total-time repetition, not sums of independently chosen component medians. Small remaining time is unclassified loop/timer overhead.

- Strong scaling: same grid size, increasing p. Speed-up = serial median / parallel median, efficiency = speed-up / p.
- Weak scaling: constant cells per rank, increasing total grid size. Weak efficiency = same-mode one-rank time / p-rank time. Perfect weak scaling keeps time constant; conventional speed-up/efficiency also appear in the CSV using a same-size serial baseline.
- Nonblocking overlap is possible, not guaranteed; actual MPI progress and available CPU resources determine its benefit. Use the measurements to choose a mode and rank count, not the assumption that eight ranks must be faster.

## 5. Files

```
src/simulation.hpp      shared deterministic model, config and file output
src/serial.cpp          serial baseline
src/mpi_engine.cpp      both MPI implementations (compile-time mode switch)
scripts/test_serial.py  independent reference test
scripts/verify.py       full-grid MPI comparison
scripts/benchmark.py    repeated checked timing and hardware collection
scripts/plot_results.py chart and summary generation
scripts/demo.py         run both modes and create dashboard
dashboard/render.py     offline HTML export from actual data
results/serial_checks.json  real serial correctness evidence
results/serial_preview/     real serial-only timing preview
results/serial_demo/        actual serial run data and dashboard
docs/                       design note, protocol/interface, viva, contribution log
Makefile, run_project.sh     build/run helpers
```

## 6. Evidence status and academic integrity

The packaged serial baseline was actually compiled with GCC 14.2, matched an independent Python reference in nine tests, and benchmarked five times at each of three sizes. Its environment was a Debian container, not your WSL machine. See `results/STATUS.md`. **A real MPI runtime was unavailable in that container and package download failed, so no real MPI executions, speed-ups or parallel charts are claimed in this ZIP.** Run `make`, `verify.py`, `benchmark.py` and `plot_results.py` on your WSL system to complete that evidence. Replace any preview results in your final report with measurements from your own machine. Do not combine container serial timings with WSL parallel timings.

The contribution log is unsigned and must be completed truthfully by both partners. Create a private Git repository and have each partner commit their own work; no repository or commit history has been created for you. Review the code and adapt it with your partner, record the use of AI assistance as required by your course, and be able to defend all design decisions. See `docs/design_note.md`, `docs/contribution_log.md`, and `docs/demo_and_viva.md`.
