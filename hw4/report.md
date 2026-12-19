# HW4 Report - Producer-Consumer

Tahmudun Nabi

## Design

The buffer is a fixed-size circular queue. In the threaded version, the workers share ordinary Python lists. In the multiprocessing version, the buffer and its read position, write position and size are stored in shared arrays because processes do not share ordinary Python variables.

Both versions use a condition variable to protect the buffer. When a producer sees that the buffer is full, it waits and releases the lock. A consumer removes an item and notifies the waiting workers so a producer can try again. The opposite happens when a consumer finds an empty buffer. The checks use while loops because another worker might change the buffer before the waiting worker gets the lock back. Processing the items happens outside the buffer's critical section so the other workers can continue.

Each item has a unique ID. After the producers finish, the main program adds one sentinel for each consumer. When a consumer receives a sentinel, it exits. The main program joins all the workers and checks that every item was consumed exactly once and that the buffer is empty.

## Testing

Both versions passed a test with one producer, one consumer and a buffer capacity of one. They also passed 20 consecutive tests each with three producers, three consumers and a buffer capacity alternating between one and two. Small random delays were used to vary the order of execution. Each of these runs consumed all 30 items exactly once and ended with an empty buffer. All worker processes were joined.

## Performance comparison

The benchmark used three producers, three consumers, 30 items per producer and a buffer capacity of two for both versions. Individual item logs were disabled during timing. Each workload was run three times using time.perf_counter(), and the median time was recorded. The measurements below were taken in a Linux x86-64 test environment running Python 3.13.5.

| Workload | Threading | Multiprocessing |
| --- | ---: | ---: |
| Simulated I/O | 0.095547 s | 0.113954 s |
| CPU-bound arithmetic | 0.544357 s | 0.209609 s |

The threaded version was slightly faster for the simulated I/O workload. Threads can make progress while other threads are sleeping, and they have less startup overhead than separate processes. For the CPU-bound workload, multiprocessing was faster because each process has its own Python interpreter and GIL. The threaded version cannot execute Python bytecode in multiple threads at the same time under the usual GIL-enabled interpreter. In this test, multiprocessing took less than half the time for the CPU-bound workload.

Overall, threads were simpler to share data between and worked well for the I/O workload. Processes required explicit shared memory but performed better for the CPU-heavy work. The exact times can change depending on the machine and the number of available CPU cores.
