import threading


class Allocator:
    def __init__(self, capacity=1024):
        self.capacity = capacity
        # Each block stores its starting address, length and owner (None if free).
        self.blocks = [(0, capacity, None)]
        self.lock = threading.Lock()

    def allocate(self, size, owner):
        if size <= 0 or owner is None:
            raise ValueError("Size must be positive and owner must be set")
        with self.lock:
            for i, (start, length, current) in enumerate(self.blocks):
                if current is None and length >= size:
                    self.blocks[i] = (start, size, owner)
                    if length > size:
                        self.blocks.insert(i + 1, (start + size, length - size, None))
                    return start
        return None

    def free(self, address):
        with self.lock:
            for i, (start, length, owner) in enumerate(self.blocks):
                if start == address and owner is not None:
                    self.blocks[i] = (start, length, None)
                    merged = []
                    for block in self.blocks:
                        if merged and merged[-1][2] is None and block[2] is None:
                            previous = merged.pop()
                            merged.append((previous[0], previous[1] + block[1], None))
                        else:
                            merged.append(block)
                    self.blocks = merged
                    return True
        return False

    def snapshot(self):
        with self.lock:
            return list(self.blocks)

    def show(self):
        blocks = self.snapshot()
        print("Address  Size  Owner")
        for start, size, owner in blocks:
            print(f"{start:>7}  {size:>4}  {owner if owner is not None else 'free'}")
        free = sum(size for _, size, owner in blocks if owner is None)
        print(f"Toy memory: {self.capacity - free} used, {free} free")


allocator = Allocator()


def memstat():
    print("Linux memory statistics:")
    try:
        with open("/proc/meminfo") as file:
            for line in file:
                if line.split(":")[0] in ("MemTotal", "MemAvailable", "MemFree", "SwapTotal", "SwapFree"):
                    print(line.strip())
    except OSError as error:
        print(f"Cannot read /proc/meminfo: {error}")
    allocator.show()


def handle_memory(args):
    if args[0] == "memstat":
        memstat()
    elif args[0] == "alloc":
        try:
            if len(args) != 2:
                raise ValueError
            address = allocator.allocate(int(args[1]), "manual")
            print("Out of toy memory" if address is None else f"Allocated at {address}")
        except ValueError:
            print("Usage: alloc positive_size")
    elif args[0] == "free":
        try:
            if len(args) != 2:
                raise ValueError
            print("Freed" if allocator.free(int(args[1])) else "Invalid address")
        except ValueError:
            print("Usage: free address")
    elif args[0] == "memmap":
        allocator.show()
    else:
        return False
    return True
