#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
case "${1:-demo}" in
  build) make all ;;
  serial) shift; make serial; ./bin/serial "$@" ;;
  demo) shift; make all; python3 scripts/demo.py "$@" ;;
  verify) shift; make all; python3 scripts/verify.py "$@" ;;
  benchmark) shift; make all; python3 scripts/benchmark.py "$@" ;;
  plots) shift; python3 scripts/plot_results.py "$@" ;;
  all) make all; python3 scripts/verify.py; python3 scripts/demo.py; python3 scripts/benchmark.py; python3 scripts/plot_results.py ;;
  *) echo 'Usage: bash run_project.sh {build|serial|demo|verify|benchmark|plots|all} [options]' >&2; exit 2 ;;
esac
