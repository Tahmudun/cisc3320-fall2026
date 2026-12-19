import sys


class Allocator:
    def __init__(self, size=1000):
        if not isinstance(size, int) or size <= 0:
            raise ValueError('Pool size must be positive')
        self.size = size
        self.policy = 'first'
        # Each block is (start, size, name). None means the block is free.
        self.blocks = [(0, size, None)]
        self.freed = set()

    def set_policy(self, policy):
        if policy not in ('first', 'best', 'worst'):
            raise ValueError('Policy must be first, best or worst')
        self.policy = policy

    def alloc(self, name, size):
        if not isinstance(name, str) or not name or not isinstance(size, int) or size <= 0:
            raise ValueError('Name and positive size required')
        for start, length, owner in self.blocks:
            if owner == name:
                raise ValueError('Name already allocated: ' + name)

        chosen = None
        for i in range(len(self.blocks)):
            start, length, owner = self.blocks[i]
            if owner is not None or length < size:
                continue
            if chosen is None:
                chosen = i
            elif self.policy == 'best' and length < self.blocks[chosen][1]:
                chosen = i
            elif self.policy == 'worst' and length > self.blocks[chosen][1]:
                chosen = i
            if self.policy == 'first':
                break

        if chosen is None:
            raise MemoryError('Out of memory: no hole fits ' + str(size) + ' bytes')

        start, length, owner = self.blocks[chosen]
        self.blocks[chosen] = (start, size, name)
        if length > size:
            self.blocks.insert(chosen + 1, (start + size, length - size, None))
        self.freed.discard(name)
        self.check()
        return start

    def free(self, name):
        if not isinstance(name, str) or not name:
            raise ValueError('Name required')
        for i in range(len(self.blocks)):
            start, length, owner = self.blocks[i]
            if owner == name:
                self.blocks[i] = (start, length, None)
                self.freed.add(name)
                break
        else:
            if name in self.freed:
                raise ValueError('Double free: ' + name)
            raise ValueError('Unknown name: ' + name)

        # Merge neighboring free blocks in address order.
        merged = []
        for address, size, owner in self.blocks:
            if merged and owner is None and merged[-1][2] is None:
                prev_start, prev_size, _ = merged[-1]
                merged[-1] = (prev_start, prev_size + size, None)
            else:
                merged.append((address, size, owner))
        self.blocks = merged
        self.check()
        for address, size, owner in self.blocks:
            if owner is None and address <= start < address + size:
                return address, size

    def stats(self):
        holes = [size for start, size, name in self.blocks if name is None]
        total_free = sum(holes)
        largest = max(holes) if holes else 0
        frag = 1 - largest / total_free if total_free else 0
        return {'pool': self.size, 'used': self.size - total_free,
                'free': total_free, 'holes': len(holes),
                'largest': largest, 'fragmentation': frag}

    def memory_map(self):
        return self.blocks[:]

    def check(self):
        end = 0
        for start, size, name in self.blocks:
            assert start == end and size > 0
            end = start + size
        assert end == self.size
        s = self.stats()
        assert s['used'] + s['free'] == self.size


def print_stats(pool):
    s = pool.stats()
    print(f"pool {s['pool']}   used {s['used']}   free {s['free']}   holes {s['holes']}")
    print(f"largest hole {s['largest']}   fragmentation {s['fragmentation']:.1%}")
    holes = [f'[{start}-{start + size})' for start, size, name in pool.memory_map()
             if name is None]
    print('free list:', ' '.join(holes) if holes else 'empty')


def main():
    try:
        if len(sys.argv) > 2:
            raise ValueError('Usage: python3 allocator.py [pool_size]')
        pool = Allocator(int(sys.argv[1]) if len(sys.argv) == 2 else 1000)
    except ValueError as e:
        print('Error:', e)
        return

    print('Commands: alloc NAME SIZE, free NAME, stats, map, policy first/best/worst, exit')
    while True:
        try:
            parts = input('alloc> ').split()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not parts:
            continue
        command = parts[0].lower()
        try:
            if command == 'alloc' and len(parts) == 3:
                name, size = parts[1], int(parts[2])
                start = pool.alloc(name, size)
                print(f'{name}: {size} bytes at [{start}-{start + size})')
            elif command == 'free' and len(parts) == 2:
                start, size = pool.free(parts[1])
                print(f'{parts[1]} freed (hole [{start}-{start + size}) {size} bytes)')
            elif command == 'stats' and len(parts) == 1:
                print_stats(pool)
            elif command == 'map' and len(parts) == 1:
                for start, size, name in pool.memory_map():
                    label = name if name is not None else 'free'
                    print(f'[{start}-{start + size}) {size} bytes: {label}')
            elif command == 'policy' and len(parts) == 2:
                pool.set_policy(parts[1].lower())
                print('policy:', pool.policy + '-fit')
            elif command == 'exit' and len(parts) == 1:
                break
            else:
                print('Error: invalid command or arguments')
        except (ValueError, MemoryError) as e:
            print('Error:', e)


if __name__ == '__main__':
    main()
