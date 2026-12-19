# HW5 - Memory Allocator Report

Tahmudun Nabi

## Implementation

The allocator simulates a pool of 1000 bytes by default. Instead of storing the bytes themselves, it keeps a list of blocks and tracks where each block starts, how big it is and whether it is free. When an allocation is made, the program finds a hole based on the selected policy. If the hole is bigger than the request, it splits the hole and leaves the rest available. When a block is freed, any free blocks next to it are merged.

## Fragmentation

I used the following formula for external fragmentation:

External fragmentation = (1 - largest hole / total free memory) * 100%

If there is no free memory, the program displays 0% since there are no free holes to measure. I did not add alignment or headers, so the simulator does not have internal fragmentation from rounding or headers.

For the example with A = 200, B = 300 and C = 150, freeing B gives the following results:

| Used | Free | Holes | Largest hole | Fragmentation |
| --- | --- | --- | --- | --- |
| 350 | 650 | 2 | 350 | 46.2% |

## Comparing the policies

The nine-operation workload gives these results:

| Policy | E address | F address | Free memory | Largest hole | Fragmentation |
| --- | --- | --- | --- | --- | --- |
| First-fit | 200 | 650 | 270 | 250 | 7.4% |
| Best-fit | 200 | 650 | 270 | 250 | 7.4% |
| Worst-fit | 650 | 200 | 270 | 200 | 25.9% |

First-fit and best-fit ended up with the same result for this particular workload. Worst-fit placed E in a different hole, which changed where F was placed and left more fragmented free space. All three policies failed to allocate G, which needed 260 bytes. Even though there were 270 bytes free, none of the holes were large enough on their own.

## Testing

The test script checks exact fits, merging free blocks on both sides, duplicate allocations, invalid sizes, unknown names, double frees and requests that are too large. It also checks that freeing all remaining allocations restores the original pool to one free block. The tests passed in the Linux test environment.
