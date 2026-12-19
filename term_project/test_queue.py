import threading
import time
from job_queue import JobQueue

queue = JobQueue()
completed = []
completed_lock = threading.Lock()


def worker():
    while True:
        job = queue.get()
        if job is None:
            break
        time.sleep(0.02)
        with completed_lock:
            completed.append(job)
            print(f"{threading.current_thread().name} completed job {job}")


workers = [threading.Thread(target=worker, name=f"Worker {i + 1}")
           for i in range(3)]
for thread in workers:
    thread.start()
for i in range(1, 11):
    queue.put(i)
queue.close()
for thread in workers:
    thread.join()

print("Completed jobs:", sorted(completed))
print("Remaining jobs:", queue.size())
assert sorted(completed) == list(range(1, 11))
assert queue.size() == 0
print("Queue test passed.")
