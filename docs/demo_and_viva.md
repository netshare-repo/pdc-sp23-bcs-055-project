# Five-minute demonstration and viva preparation

## Live demonstration (suggested)

1. **0:00–0:45** — Explain S/I/R, the four-neighbor rule, seed and two buffers. Show the strip and halo message table in interfaces.md.
2. **0:45–1:45** — Run `python3 scripts/demo.py`. Show matching serial/blocking/nonblocking checksums and open `results/demo/dashboard.html`. Explain that the map is the final state and slider shows statistics from earlier steps.
3. **1:45–2:30** — Run the uneven 19×23 example (see README); show `cmp` success and the saved verification.json from the full run. Explain one-row case.
4. **2:30–4:15** — Show the actual charts from your WSL benchmark. Explain speed-up, efficiency, strong vs weak scaling, exposed halo time and statistics interval trade-off. State hardware and oversubscription if applicable.
5. **4:15–5:00** — Explain why the recommended mode/rank count was chosen, what the limitations are, and show both partners' actual contributions.

Do not start a long full benchmark during the five-minute demo. Save genuine results beforehand. A terminal failure is not evidence of correctness; resolve it before submission.

## Likely viva questions

**Why two grids?** Reading/writing the same array would allow a newly infected cell to infect another during the same step. Old/next buffers enforce synchronous updates and prevent interference with communication.

**What is a halo?** A copy of a neighboring rank's boundary row. It is required for the four-neighbor update at a strip edge because ranks do not share memory.

**Why does Sendrecv avoid deadlock?** Each call combines send and matching receive. All ranks use consistent tags and directions, and physical boundaries use MPI_PROC_NULL. A send-first ring can block when sends need matching receives.

**How does nonblocking overlap work?** Post receives and sends, compute interior rows while the messages may progress, then Waitall and compute edge rows. There is no actual overlap guarantee without MPI progress.

**How is reproducibility ensured?** The seed, global cell ID, time and neighbor direction determine each random draw, independent of rank count, execution order or decomposition. We compare exact integer ages and population counts.

**How do you split 19 rows across 4 ranks?** 5,5,5,4 rows; offsets 0,5,10,15. Counts for a 23-column grid are 115,115,115,92 cells; Gatherv displacements are 0,115,230,345.

**Why use Gatherv rather than Gather?** Each rank can own different numbers of cells. Gatherv accepts different counts/displacements and reconstructs the original row-major grid.

**Why Reduce rather than Allreduce for SIR?** Only root writes global statistics. Allreduce would distribute unnecessary copies to every rank. The code does use Allreduce with MAXLOC for timing selection because all ranks need to know the slowest rank before its components are broadcast.

**What is strong vs weak scaling?** Strong: fixed global grid, increasing workers. Weak: fixed local cells per rank, increasing global grid. Weak ideal runtime stays constant.

**Why might more processes be slower?** Halo/collective latency, synchronization, oversubscription, memory bandwidth and shrinking useful work per rank. Explain the actual chart, not an assumed result.

**How was timing made fair?** Same machine, grid, model, compilation optimization and loop timing boundaries; five runs and median; initialization and output excluded, final gather measured separately. Serial records all step counts, whereas MPI only reduces at requested steps.

**Is this a public-health prediction?** No. It is a simplified deterministic-seeded simulation without real contact data, mobility, intervention, demographics or calibrated epidemiology.
