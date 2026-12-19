import argparse
import multiprocessing as mp
import random
import threading
import time

STOP = -1


class Buffer:
    def __init__(self, capacity, context=None, verbose=True):
        self.capacity = capacity
        self.verbose = verbose
        if context is None:
            self.data = [0] * capacity
            self.state = [0, 0, 0]  # read position, write position, size
            self.cond = threading.Condition()
        else:
            self.data = context.Array('i', capacity, lock=False)
            self.state = context.Array('i', 3, lock=False)
            self.cond = context.Condition()

    def log(self, message):
        if self.verbose:
            print(message, flush=True)

    def put(self, item, name):
        with self.cond:
            while self.state[2] == self.capacity:
                self.log(f'[{name}] buffer full - waiting')
                self.cond.wait()
                self.log(f'[{name}] resumed')
            self.data[self.state[1]] = item
            self.state[1] = (self.state[1] + 1) % self.capacity
            self.state[2] += 1
            assert 0 <= self.state[2] <= self.capacity
            if item != STOP:
                self.log(f'[{name}] produced item {item}  buffer size: {self.state[2]}')
            self.cond.notify_all()

    def get(self, name):
        with self.cond:
            while self.state[2] == 0:
                self.log(f'[{name}] buffer empty - waiting')
                self.cond.wait()
                self.log(f'[{name}] resumed')
            item = self.data[self.state[0]]
            self.state[0] = (self.state[0] + 1) % self.capacity
            self.state[2] -= 1
            assert 0 <= self.state[2] <= self.capacity
            if item == STOP:
                self.log(f'[{name}] received stop signal - exiting  buffer size: {self.state[2]}')
            else:
                self.log(f'[{name}] consumed item {item}  buffer size: {self.state[2]}')
            self.cond.notify_all()
            return item


def producer(number, buffer, items, workload):
    rng = random.Random(number)
    for i in range(items):
        if workload == 'io':
            time.sleep(rng.uniform(0.0002, 0.001))
        buffer.put(number * items + i, f'producer {number + 1}')


def consumer(number, buffer, seen, seen_lock, workload):
    rng = random.Random(100 + number)
    while True:
        item = buffer.get(f'consumer {number + 1}')
        if item == STOP:
            return
        # Process the item outside the buffer's critical section.
        if workload == 'io':
            time.sleep(rng.uniform(0.002, 0.004))
        elif workload == 'cpu':
            result = item
            for _ in range(100000):
                result = (result * 31 + 7) % 100003
        with seen_lock:
            seen[item] += 1


def run(mode, producers=3, consumers=3, items=10, capacity=2,
        workload='io', verbose=True):
    start = time.perf_counter()
    total = producers * items
    if mode == 'threading':
        worker = threading.Thread
        buffer = Buffer(capacity, verbose=verbose)
        seen = [0] * total
        seen_lock = threading.Lock()
    else:
        context = mp.get_context()
        worker = context.Process
        buffer = Buffer(capacity, context, verbose)
        seen = context.Array('i', total, lock=False)
        seen_lock = context.Lock()

    producer_workers = [worker(target=producer, args=(i, buffer, items, workload))
                        for i in range(producers)]
    consumer_workers = [worker(target=consumer, args=(i, buffer, seen, seen_lock, workload))
                        for i in range(consumers)]
    for w in consumer_workers + producer_workers:
        w.start()
    for w in producer_workers:
        w.join()

    # No producer can add more work now. Send one stop item per consumer.
    for _ in range(consumers):
        buffer.put(STOP, 'main')
    for w in consumer_workers:
        w.join()

    if mode == 'multiprocessing':
        if any(w.exitcode != 0 for w in producer_workers + consumer_workers):
            raise RuntimeError('A worker process failed')
        if any(w.is_alive() for w in producer_workers + consumer_workers):
            raise RuntimeError('A worker process is still running')
    elapsed = time.perf_counter() - start
    consumed = sum(seen)
    remaining = buffer.state[2]
    # Checking each ID detects duplicates and missing items, not just equal totals.
    if remaining != 0 or any(count != 1 for count in seen):
        raise RuntimeError('Buffer validation failed')
    print(f'{mode}: all producers finished, all consumers finished, '
          f'{remaining} items left; produced={total}, consumed={consumed}; '
          f'every item consumed once; time={elapsed:.6f}s', flush=True)
    return elapsed


def main(mode):
    parser = argparse.ArgumentParser(description=f'Producer-consumer using {mode}')
    parser.add_argument('--producers', type=int, default=3)
    parser.add_argument('--consumers', type=int, default=3)
    parser.add_argument('--items', type=int, default=10)
    parser.add_argument('--capacity', type=int, default=2)
    parser.add_argument('--workload', choices=['io', 'cpu'], default='io')
    parser.add_argument('--quiet', action='store_true')
    args = parser.parse_args()
    if min(args.producers, args.consumers, args.items, args.capacity) < 1:
        parser.error('All counts must be positive')
    run(mode, args.producers, args.consumers, args.items, args.capacity,
        args.workload, not args.quiet)
