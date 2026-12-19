from collections import deque
import threading


class JobQueue:
    def __init__(self):
        self.queue = deque()
        self.lock = threading.Lock()
        self.condition = threading.Condition(self.lock)
        self.closed = False

    def put(self, job):
        with self.condition:
            if self.closed:
                raise RuntimeError("Queue is closed")
            self.queue.append(job)
            self.condition.notify()

    def get(self):
        with self.condition:
            while not self.queue and not self.closed:
                self.condition.wait()
            if not self.queue:
                return None
            return self.queue.popleft()

    def size(self):
        with self.lock:
            return len(self.queue)

    def close(self):
        with self.condition:
            self.closed = True
            self.condition.notify_all()
