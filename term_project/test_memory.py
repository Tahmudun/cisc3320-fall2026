from memory import Allocator, memstat

memory = Allocator(100)
a = memory.allocate(20, "A")
b = memory.allocate(30, "B")
c = memory.allocate(10, "C")
assert (a, b, c) == (0, 20, 50)
assert memory.free(b)
assert memory.allocate(15, "D") == 20
assert memory.free(20)
assert memory.free(a)
assert memory.snapshot()[0] == (0, 50, None)
assert memory.free(c)
assert memory.snapshot() == [(0, 100, None)]
assert memory.allocate(101, "too large") is None
assert not memory.free(500)
print("First-fit reuse and coalescing passed.")
memstat()
print("Memory tests passed.")
