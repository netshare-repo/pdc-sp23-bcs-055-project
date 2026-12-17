CXX = g++
MPICXX = mpic++
CXXFLAGS = -O3 -std=c++17 -Wall -Wextra -Wpedantic
.PHONY: all clean serial verify benchmark demo
all: bin/serial bin/mpi_blocking bin/mpi_nonblocking
serial: bin/serial
bin:
	mkdir -p bin
bin/serial: src/serial.cpp src/simulation.hpp | bin
	$(CXX) $(CXXFLAGS) $< -o $@
bin/mpi_blocking: src/mpi_engine.cpp src/simulation.hpp | bin
	$(MPICXX) $(CXXFLAGS) -DNONBLOCKING=0 $< -o $@
bin/mpi_nonblocking: src/mpi_engine.cpp src/simulation.hpp | bin
	$(MPICXX) $(CXXFLAGS) -DNONBLOCKING=1 $< -o $@
verify: all
	python3 scripts/verify.py
benchmark: all
	python3 scripts/benchmark.py
demo: all
	python3 scripts/demo.py
clean:
	rm -rf bin
