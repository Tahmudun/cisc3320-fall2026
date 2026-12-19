import sys
from scheduler import Scheduler

# Use process CPU time, not wall time: a stopped job cannot consume CPU.
work = "import time; end=time.process_time()+0.24\nwhile time.process_time()<end: pass"

for policy in ("fcfs", "rr"):
    print(f"\nTesting {policy.upper()}")
    scheduler = Scheduler()
    scheduler.policy = policy
    scheduler.quantum = 0.08
    for _ in range(3):
        scheduler.submit([sys.executable, "-c", work])
    jobs = scheduler.run()
    scheduler.stats()
    assert len(jobs) == 3
    assert all(j.returncode == 0 for j in jobs)
    assert all(0 <= j.wait <= j.turnaround for j in jobs)
    if policy == "fcfs":
        assert scheduler.trace == [1, 2, 3]
    else:
        assert scheduler.trace[:3] == [1, 2, 3]
        assert all(j.slices > 1 for j in jobs)
    print("Dispatch order:", scheduler.trace)
print("Scheduler tests passed.")
