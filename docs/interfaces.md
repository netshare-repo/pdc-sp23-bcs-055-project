# Interface agreement and algorithm reference

## Partner integration contract

- C++ `sir::Config`: grid rows/columns, step count, recovery duration, integer infection/initial percentages, unsigned 64-bit seed, statistics interval and optional output directory.
- `sir::update_rows(old,next,first,last,offset,config,step,counts)`: inclusive local row range; row 0 and local_rows+1 are halos. `offset` is the global index of the first owned row. It reads old, writes next and accumulates three counters. Empty interior ranges do nothing.
- Cell representation: signed `int`: 0 S, >0 infectious age, -1 R. Row-major contiguous layout. Missing boundaries contain zero.
- `statistics.csv`: step,susceptible,infected,recovered. Serial every step; MPI at 0, k, 2k, … and final step.
- `final_grid.csv`: R rows of C integer cells. Includes ages, not just state categories. `metadata.txt`: key=value pairs for run settings and checksum.
- `RESULT` terminal fields: mode,ranks,rows,cols,steps,checksum,susceptible,infected,recovered,total_s,compute_s,halo_s,stats_s,gather_s.

## Communication contract

| Message | Source | Destination | Tag | Data |
|---|---|---|---:|---|
| First owned row | rank r | rank r−1 | 10 | C MPI_INT |
| Last owned row | rank r | rank r+1 | 11 | C MPI_INT |
| Top halo receive | rank r−1 | rank r | 11 | C MPI_INT |
| Bottom halo receive | rank r+1 | rank r | 10 | C MPI_INT |

First/last ranks use MPI_PROC_NULL. The old array is read-only during exchange; next is separately allocated. In the nonblocking version, the computation of rows 2..local−1 never reads halo receive buffers. After Waitall, row 1 and (if distinct) row local are computed. Both methods update identical cells from the identical previous time step. No collective is conditional on rank alone: all ranks participate at the same step; only rank 0 consumes reduced data.

## Flow

Parse on root → broadcast options → split rows → local deterministic initialization → initial reduce → repeat [halo exchange, update, swap, periodic reduce] → variable-count gather → root outputs grid, statistics and timings → finalize.

The project uses `MPI_Bcast`, `MPI_Sendrecv`, `MPI_Isend`, `MPI_Irecv`, `MPI_Waitall`, `MPI_Reduce`, `MPI_Gatherv`, `MPI_Allreduce` (critical-rank timing selection), and `MPI_Wtime`. The serial baseline does not require MPI.
