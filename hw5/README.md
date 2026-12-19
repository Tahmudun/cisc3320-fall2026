# HW5 - Memory Allocator Simulator

Tahmudun Nabi | CISC 3320

## Running the program

From the hw5 folder, run:

```bash
python3 allocator.py
```

The default pool is 1000 bytes. To use a different size, pass it as an argument:

```bash
python3 allocator.py 500
```

Commands:

- `alloc A 200` allocates 200 bytes under the name A.
- `free A` releases the block named A.
- `policy first`, `policy best`, or `policy worst` changes the placement policy.
- `stats` displays memory usage and fragmentation.
- `map` displays every block in address order.
- `exit` closes the program.

## Design

I used one list of blocks sorted by starting address. Each block stores its start, size and name. A block with no name is free. The program only keeps track of the blocks, not the actual contents of memory.

First-fit stops at the first hole large enough for the request. Best-fit looks for the smallest hole that fits, and worst-fit looks for the largest. If two holes are the same size, the one with the lower address is chosen.

When an allocation is smaller than the hole, the hole is split into an allocated block and a remaining free block. An exact fit does not create a new hole. When a block is freed, the list is scanned in address order to merge neighboring free blocks. This also handles a free block with a hole on both sides.

Invalid sizes, duplicate names, unknown names, double frees and requests that do not fit are rejected before changing the list. The allocator checks that the blocks cover the entire pool without gaps or overlaps and that used plus free equals the pool size.

The allocator returns results instead of printing them directly, so the same class can be imported into PyShell. The command loop handles the output. If the pool is full, an allocation fails rather than waiting for space. The standalone simulator runs one command at a time; shared use in PyShell would need a lock around access to the allocator.

## Tests

```bash
python3 test_allocator.py
```

The test script runs the same allocation sequence with all three policies, checks the expected stats example, tests exact fits and coalescing on both sides, and checks that failed operations leave the memory map unchanged.

See `report.md` for the fragmentation formula and results.
