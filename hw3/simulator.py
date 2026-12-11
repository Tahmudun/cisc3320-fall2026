import argparse
import copy
from collections import deque


class SimProcess:
    def __init__(self, pid, arrival_time, burst_time, priority=0):
        self.pid = pid
        self.arrival_time = arrival_time
        self.burst_time = burst_time
        self.remaining_time = burst_time
        self.priority = priority
        self.start_time = None
        self.completion_time = None


def read_workload(filename):
    processes = []
    with open(filename) as file:
        for line in file:
            if line.strip():
                pid, arrival, burst, priority = line.strip().split(',')
                p = SimProcess(pid.strip(), int(arrival), int(burst), int(priority))
                if p.arrival_time < 0 or p.burst_time <= 0:
                    raise ValueError('Arrival must be nonnegative and burst must be positive.')
                for other in processes:
                    if other.pid == p.pid:
                        raise ValueError('Process IDs must be unique.')
                processes.append(p)
    if not processes:
        raise ValueError('Workload is empty.')
    return processes


# Run a process for the requested time and record its timestamps.
def run_process(p, time, duration, segments):
    if p.start_time is None:
        p.start_time = time
    end = time + duration
    segments.append((p.pid, time, end))
    p.remaining_time -= duration
    if p.remaining_time == 0:
        p.completion_time = end
    return end


# FCFS, SJF and Priority differ only in how they pick a ready process.
def nonpreemptive(processes, algorithm):
    pending = sorted(processes, key=lambda p: p.arrival_time)
    segments = []
    time = 0
    while pending:
        ready = [p for p in pending if p.arrival_time <= time]
        if not ready:
            time = pending[0].arrival_time
            continue
        if algorithm == 'fcfs':
            p = ready[0]
        elif algorithm == 'sjf':
            p = min(ready, key=lambda p: p.burst_time)
        else:
            # Lower priority number means higher priority. Age every 5 ticks.
            p = min(ready, key=lambda p: p.priority - (time - p.arrival_time) // 5)
        time = run_process(p, time, p.burst_time, segments)
        pending.remove(p)
    return segments


def fcfs_schedule(processes, quantum=None):
    return nonpreemptive(processes, 'fcfs')


def sjf_schedule(processes, quantum=None):
    return nonpreemptive(processes, 'sjf')


def priority_schedule(processes, quantum=None):
    return nonpreemptive(processes, 'priority')


# Move newly arrived processes into a ready queue.
def add_arrivals(pending, ready, time):
    while pending and pending[0].arrival_time <= time:
        ready.append(pending.popleft())


def round_robin_schedule(processes, quantum=None):
    if quantum is None:
        quantum = 4
    if quantum <= 0:
        raise ValueError('Quantum must be positive.')
    pending = deque(sorted(processes, key=lambda p: p.arrival_time))
    ready = deque()
    segments = []
    time = 0
    while pending or ready:
        add_arrivals(pending, ready, time)
        if not ready:
            time = pending[0].arrival_time
            continue
        p = ready.popleft()
        duration = min(quantum, p.remaining_time)
        time = run_process(p, time, duration, segments)
        add_arrivals(pending, ready, time)
        if p.remaining_time > 0:
            ready.append(p)
    return segments


def mlfq_schedule(processes, quantum=None):
    if quantum is None:
        quantum = 4
    if quantum <= 0:
        raise ValueError('Quantum must be positive.')
    quantums = [quantum, quantum * 2, quantum * 4]
    queues = [deque(), deque(), deque()]
    pending = deque(sorted(processes, key=lambda p: p.arrival_time))
    used = {}
    for p in processes:
        used[p.pid] = 0
        p.trace = []
    segments = []
    time = 0
    while pending or queues[0] or queues[1] or queues[2]:
        add_arrivals(pending, queues[0], time)
        if not any(queues):
            time = pending[0].arrival_time
            continue

        # Always select the highest nonempty queue.
        level = 0
        while not queues[level]:
            level += 1
        p = queues[level].popleft()
        start = time
        duration = min(quantums[level] - used[p.pid], p.remaining_time)
        # A new Q0 arrival interrupts work in Q1 or Q2.
        if level > 0 and pending:
            duration = min(duration, pending[0].arrival_time - time)
        # Interrupt a slice at each 50-tick priority boost.
        boost_time = (time // 50 + 1) * 50
        duration = min(duration, boost_time - time)
        time = run_process(p, time, duration, segments)
        used[p.pid] += duration
        add_arrivals(pending, queues[0], time)

        if p.remaining_time == 0:
            action = f'Finishes at t={time}'
        elif time == boost_time:
            queues[level].append(p)
            action = 'Priority boost'
        elif used[p.pid] == quantums[level]:
            used[p.pid] = 0
            next_level = min(level + 1, 2)
            queues[next_level].append(p)
            action = f'Full quantum -> Q{next_level}'
        else:
            # Preserve the unused part of its quantum after preemption.
            queues[level].appendleft(p)
            action = 'Preempted by Q0 arrival'
        p.trace.append((start, p.pid, level, action))

        if time == boost_time:
            for level in range(1, 3):
                while queues[level]:
                    queues[0].append(queues[level].popleft())
            for waiting in queues[0]:
                used[waiting.pid] = 0
    return segments


def metrics(p):
    turnaround = p.completion_time - p.arrival_time
    waiting = turnaround - p.burst_time
    response = p.start_time - p.arrival_time
    return waiting, turnaround, response


def show_results(processes):
    total_waiting = total_turnaround = total_response = 0
    print(f'{"PID":<8}{"Arrival":>9}{"Burst":>7}{"Priority":>10}{"Start":>8}'
          f'{"Completion":>13}{"Waiting":>9}{"Turnaround":>12}{"Response":>10}')
    for p in sorted(processes, key=lambda p: p.start_time):
        waiting, turnaround, response = metrics(p)
        print(f'{p.pid:<8}{p.arrival_time:>9}{p.burst_time:>7}{p.priority:>10}'
              f'{p.start_time:>8}{p.completion_time:>13}{waiting:>9}'
              f'{turnaround:>12}{response:>10}')
        total_waiting += waiting
        total_turnaround += turnaround
        total_response += response
    n = len(processes)
    averages = (total_waiting / n, total_turnaround / n, total_response / n)
    print(f'Average Waiting Time:    {averages[0]:.2f}')
    print(f'Average Turnaround Time: {averages[1]:.2f}')
    print(f'Average Response Time:   {averages[2]:.2f}')
    return averages


def main():
    algorithms = {
        'fcfs': fcfs_schedule,
        'sjf': sjf_schedule,
        'rr': round_robin_schedule,
        'priority': priority_schedule,
        'mlfq': mlfq_schedule
    }
    names = {'fcfs': 'FCFS', 'sjf': 'SJF', 'rr': 'Round Robin',
             'priority': 'Priority', 'mlfq': 'MLFQ'}
    parser = argparse.ArgumentParser(description='CPU scheduling simulator')
    parser.add_argument('--workload', required=True)
    parser.add_argument('--algo', choices=algorithms, default='fcfs')
    parser.add_argument('--compare', action='store_true')
    parser.add_argument('--quantum', type=int, default=4)
    args = parser.parse_args()
    try:
        workload = read_workload(args.workload)
        if args.quantum <= 0:
            raise ValueError('Quantum must be positive.')
    except (OSError, ValueError) as error:
        parser.error(str(error))

    selected = list(algorithms) if args.compare else [args.algo]
    results = {}
    for name in selected:
        processes = copy.deepcopy(workload)
        segments = algorithms[name](processes, args.quantum)
        print('\n' + names[name])
        if name == 'mlfq':
            trace = []
            for p in processes:
                trace.extend(p.trace)
            print('Time   PID      Queue   Action')
            for start, pid, level, action in sorted(trace):
                print(f'{start:<7}{pid:<9}Q{level:<6}{action}')
        else:
            print('Schedule:', segments)
        results[name] = show_results(processes)

    if args.compare:
        print('\nComparison Report')
        print(f'{"Algorithm":<16}{"Avg Waiting":>14}{"Avg Turnaround":>17}{"Avg Response":>15}')
        for name in selected:
            waiting, turnaround, response = results[name]
            print(f'{names[name]:<16}{waiting:>14.2f}{turnaround:>17.2f}{response:>15.2f}')


if __name__ == '__main__':
    main()
