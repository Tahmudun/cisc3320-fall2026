# HW4 Report - Producer-Consumer

Tahmudun Nabi

## Design

I used a fixed-size circular buffer for both versions. With threading, the workers can share regular Python lists. With multiprocessing, I had to use shared arrays for the buffer and its positions and size since processes have separate memory.

I used a condition variable to handle synchronization. If the buffer is full, the producer waits until a consumer removes something. If the buffer is empty, the consumer waits until a producer adds something. The condition releases the lock while a worker is waiting. I used while loops for these checks because the buffer might change again before the worker gets the lock back. The consumer does its work outside the critical section so it doesn't hold up the other workers.

Once all the producers are done, the main program adds one stop item for each consumer. The consumers exit when they receive a stop item, and the main program waits for all of them to finish using join(). Each normal item has its own ID, which makes it possible to check that nothing was lost or consumed twice.

## Testing

The test script checks both versions with one producer, one consumer and a buffer size of one. It then runs each version 20 times with three producers and three consumers, alternating between buffer sizes of one and two. The small buffers and random delays help test what happens when workers have to wait. The tests check that all items are consumed exactly once, the buffer ends up empty and the program finishes without hanging.

## Performance comparison

For the comparison, I used three producers and three consumers with 30 items per producer and a buffer size of two. I timed each version three times for both workloads using time.perf_counter() and took the median. These are the results from my Debian container (Linux x86_64, Python 3.13.5).

| Workload | Threading | Multiprocessing |
| --- | ---: | ---: |
| I/O-bound | 0.104 s | 0.116 s |
| CPU-bound | 1.583 s | 0.589 s |

For the I/O-bound workload, threading was faster in this test. Threads work well for I/O because the other threads can run while one is waiting. They also have less startup overhead than processes.

For the CPU-bound workload, multiprocessing was faster in this test. The main difference for CPU-bound work is the GIL. Threads in the same Python interpreter can't all execute Python bytecode at once, but separate processes have their own interpreters and can run on different CPU cores. Processes still have extra overhead, so the actual speedup depends on the workload and the machine.

Overall, threading was simpler when it came to sharing the buffer. Multiprocessing took a little more setup but can take better advantage of multiple CPU cores for heavier work.
