# CISC 3320 - Homework 4

Tahmudun Nabi

This program implements a bounded producer-consumer buffer using threads and processes. The two versions share the same buffer logic so they can be compared with the same workload.

## Running the programs

```bash
python3 threaded.py
python3 processes.py
python3 test_hw4.py
python3 compare.py
```

Both versions default to 3 producers, 3 consumers, 10 items per producer and a buffer capacity of 2. The settings can be changed, for example:

```bash
python3 threaded.py --producers 1 --consumers 1 --capacity 1
python3 processes.py --producers 3 --consumers 3 --capacity 2
```

The `--quiet` option hides individual buffer events. The `--workload cpu` option uses a CPU-bound workload instead of simulated I/O.

See `report.md` for the design, test results and performance comparison.
