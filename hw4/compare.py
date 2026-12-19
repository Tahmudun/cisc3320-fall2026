import platform
import statistics
import sys
from producer_consumer import run


if __name__ == '__main__':
    print(f'Environment: {platform.system()} {platform.machine()}, Python {sys.version.split()[0]}')
    print('Each run: 3 producers, 3 consumers, 30 items per producer, capacity 2.')
    for workload in ('io', 'cpu'):
        print(f'\n{workload.upper()} workload:')
        for mode in ('threading', 'multiprocessing'):
            times = [run(mode, items=30, workload=workload, verbose=False) for _ in range(3)]
            print(f'{mode} median: {statistics.median(times):.6f}s')
