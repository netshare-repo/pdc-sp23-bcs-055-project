# Evidence status

Actual evidence produced in the build container:

- Serial C++ compilation: PASS (GCC 14.2.0).
- Independent Python reference: 9 scenarios PASS (see serial_checks.json).
- Serial-only five-repetition timing for 256², 512² and 1024²: see serial_preview/; hardware.json records the container environment.
- Actual serial demo data and browser dashboard: serial_demo/.

Not yet produced: real MPI correctness results, MPI runtime timings, strong/weak scaling charts and final measured conclusions. The container has no MPI compiler/runtime; package installation failed due to DNS/network restrictions. Run the provided scripts in WSL. Do not treat the preview as your own hardware's benchmark or combine it with a different machine's timings.

`results/verification.json` and `results/benchmark/` are created only by real successful MPI tests/benchmarks. No values are fabricated.

Additional development checks: both MPI branches passed C++ syntax checking against temporary MPI API declarations (not a real MPI build); benchmark orchestration and all eight plot outputs passed an isolated mock-data smoke test; the dashboard JavaScript passed a syntax check. Neither mock inputs nor mock outputs are included. These checks do not replace a real MPI runtime test.
