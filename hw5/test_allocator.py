from allocator import Allocator, print_stats


def expect_error(pool, operation, error_type, message):
    before = pool.memory_map()
    try:
        operation()
    except error_type as e:
        assert message in str(e)
    else:
        raise AssertionError('Expected an error')
    assert pool.memory_map() == before
    pool.check()


def trace(policy):
    pool = Allocator()
    pool.set_policy(policy)
    assert pool.alloc('A', 200) == 0
    assert pool.alloc('B', 300) == 200
    assert pool.alloc('C', 150) == 500
    assert pool.alloc('D', 100) == 650
    pool.free('B')
    pool.free('D')
    e = pool.alloc('E', 280)
    f = pool.alloc('F', 100)
    holes = [(start, size) for start, size, name in pool.memory_map() if name is None]
    if policy == 'worst':
        assert (e, f) == (650, 200)
        assert holes == [(300, 200), (930, 70)]
    else:
        assert (e, f) == (200, 650)
        assert holes == [(480, 20), (750, 250)]
    expect_error(pool, lambda: pool.alloc('G', 260), MemoryError, 'Out of memory')
    print(f'{policy}-fit: E at {e}, F at {f}, G failed as expected')
    for start, size, name in pool.memory_map():
        print(f'  [{start}-{start + size}) {name if name is not None else "free"}')
    print_stats(pool)
    for name in ('A', 'C', 'E', 'F'):
        pool.free(name)
    assert pool.memory_map() == [(0, 1000, None)]


def main():
    for policy in ('first', 'best', 'worst'):
        trace(policy)

    pool = Allocator()
    pool.alloc('A', 200)
    pool.alloc('B', 300)
    pool.alloc('C', 150)
    pool.free('B')
    s = pool.stats()
    assert (s['used'], s['free'], s['holes'], s['largest']) == (350, 650, 2, 350)
    assert f"{s['fragmentation']:.1%}" == '46.2%'
    print('\nExpected stats example:')
    print_stats(pool)

    pool = Allocator(100)
    pool.alloc('A', 30)
    pool.alloc('B', 40)
    pool.alloc('C', 30)
    assert pool.stats()['holes'] == 0
    assert pool.stats()['fragmentation'] == 0
    pool.free('A')
    pool.free('C')
    pool.free('B')
    assert pool.memory_map() == [(0, 100, None)]
    assert pool.alloc('A', 100) == 0
    expect_error(pool, lambda: pool.alloc('A', 1), ValueError, 'already allocated')
    expect_error(pool, lambda: pool.alloc('X', 101), MemoryError, 'Out of memory')
    expect_error(pool, lambda: pool.alloc('X', 0), ValueError, 'positive')
    expect_error(pool, lambda: pool.alloc('X', -1), ValueError, 'positive')
    expect_error(pool, lambda: pool.free('X'), ValueError, 'Unknown name')
    pool.free('A')
    expect_error(pool, lambda: pool.free('A'), ValueError, 'Double free')
    assert pool.memory_map() == [(0, 100, None)]
    expect_error(pool, lambda: pool.set_policy('invalid'), ValueError, 'Policy')
    assert pool.policy == 'first'

    # Equal-size holes should be chosen by lowest address for every policy.
    for policy in ('first', 'best', 'worst'):
        pool = Allocator(40)
        for name in ('A', 'B', 'C', 'D'):
            pool.alloc(name, 10)
        pool.free('A')
        pool.free('C')
        pool.set_policy(policy)
        assert pool.alloc('E', 5) == 0
    # A smaller fitting hole later in the list distinguishes best-fit.
    for policy, expected in (('first', 0), ('best', 50), ('worst', 0)):
        pool = Allocator(100)
        pool.alloc('A', 40)
        pool.alloc('B', 10)
        pool.alloc('C', 20)
        pool.alloc('D', 30)
        pool.free('A')
        pool.free('C')
        pool.set_policy(policy)
        assert pool.alloc('E', 15) == expected
    print('\nAll allocator tests passed.')


if __name__ == '__main__':
    main()
