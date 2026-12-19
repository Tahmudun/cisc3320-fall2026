import os
import signal
import subprocess
import threading
import time
from job_queue import JobQueue
from memory import allocator


class ScheduledJob:
    def __init__(self, job_id, args):
        self.job_id = job_id
        self.args = args
        self.process = None
        self.arrival = None
        self.ready_since = None
        self.wait = 0.0
        self.turnaround = 0.0
        self.slices = 0
        self.returncode = None
        self.error = None
        self.memory_address = None


class Scheduler:
    def __init__(self):
        self.policy = "rr"
        self.quantum = 0.1
        self.pending = []
        self.completed = []
        self.next_id = 1
        self.trace = []

    def submit(self, args):
        job = ScheduledJob(self.next_id, list(args))
        self.next_id += 1
        self.pending.append(job)
        return job

    def run(self):
        if not self.pending:
            print("No queued jobs.")
            return []
        queue = JobQueue()
        jobs = self.pending
        self.pending = []
        self.completed = []
        self.trace = []
        # Release the entire batch at once for comparable scheduling results.
        arrival = time.monotonic()
        for job in jobs:
            job.arrival = arrival
            job.ready_since = arrival
            queue.put(job)

        def worker():
            remaining = len(jobs)
            while remaining:
                job = queue.get()
                job.wait += time.monotonic() - job.ready_since
                job.slices += 1
                self.trace.append(job.job_id)
                print(f"[{self.policy.upper()}] running job {job.job_id}", flush=True)
                try:
                    if job.process is None:
                        # Simulated allocation, not actual process RSS.
                        job.memory_address = allocator.allocate(64, f'job {job.job_id}')
                        if job.memory_address is None:
                            raise ValueError('Insufficient toy memory')
                        print(f'Memory: job {job.job_id} allocated 64 units at {job.memory_address}', flush=True)
                        job.process = subprocess.Popen(
                            job.args, stdin=subprocess.DEVNULL,
                            start_new_session=True)
                    else:
                        os.killpg(job.process.pid, signal.SIGCONT)

                    if self.policy == "fcfs":
                        job.returncode = job.process.wait()
                    else:
                        try:
                            job.returncode = job.process.wait(timeout=self.quantum)
                        except subprocess.TimeoutExpired:
                            # Wait until the process has actually stopped before
                            # allowing another job to run.
                            try:
                                os.killpg(job.process.pid, signal.SIGSTOP)
                            except ProcessLookupError:
                                pass
                            _, status = os.waitpid(job.process.pid, os.WUNTRACED)
                            if os.WIFSTOPPED(status):
                                job.ready_since = time.monotonic()
                                queue.put(job)
                                continue
                            job.returncode = os.waitstatus_to_exitcode(status)
                            job.process.returncode = job.returncode
                except (OSError, ValueError) as error:
                    job.error = str(error)
                    if job.process is not None:
                        try:
                            os.killpg(job.process.pid, signal.SIGKILL)
                        except ProcessLookupError:
                            pass
                        job.returncode = job.process.wait()

                if job.memory_address is not None:
                    allocator.free(job.memory_address)
                    print(f'Memory: job {job.job_id} released its block', flush=True)
                job.turnaround = time.monotonic() - job.arrival
                self.completed.append(job)
                remaining -= 1
            queue.close()

        thread = threading.Thread(target=worker, name="scheduler-worker")
        thread.start()
        thread.join()
        return self.completed

    def stats(self):
        if not self.completed:
            print("No completed batch.")
            return
        print("ID  Wait(s)  Turnaround(s)  Slices  Exit")
        for job in sorted(self.completed, key=lambda j: j.job_id):
            result = job.error if job.error else job.returncode
            print(f"{job.job_id:<3} {job.wait:>7.3f}  {job.turnaround:>13.3f}"
                  f"  {job.slices:>6}  {result}")
        count = len(self.completed)
        print(f"Average wait: {sum(j.wait for j in self.completed)/count:.3f}s")
        print(f"Average turnaround: {sum(j.turnaround for j in self.completed)/count:.3f}s")


scheduler = Scheduler()


def handle_command(args):
    command = args[0]
    if command == "submit":
        if len(args) < 2:
            print("Usage: submit command [arguments]")
        else:
            job = scheduler.submit(args[1:])
            print(f"Queued job {job.job_id}: {' '.join(job.args)}")
    elif command == "queue":
        for job in scheduler.pending:
            print(f"[{job.job_id}] {' '.join(job.args)}")
        if not scheduler.pending:
            print("Queue is empty.")
    elif command == "policy":
        if len(args) == 1:
            print(f"Policy: {scheduler.policy}; quantum: {scheduler.quantum}s")
        elif len(args) == 2 and args[1] in ("rr", "fcfs"):
            scheduler.policy = args[1]
            print(f"Policy: {scheduler.policy}")
        else:
            print("Usage: policy [rr|fcfs]")
    elif command == "run":
        scheduler.run()
        scheduler.stats()
    elif command == "stats":
        scheduler.stats()
    else:
        return False
    return True
