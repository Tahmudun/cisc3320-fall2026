from toyfs import ToyFS, FSError
import os
import tempfile


def fails(fs, message, operation, *args):
    before = bytes(fs.disk)
    try:
        operation(*args)
    except FSError as e:
        assert message in str(e), str(e)
    else:
        raise AssertionError('Expected error: ' + message)
    assert bytes(fs.disk) == before
    assert fs.check()


def run_tests():
    fs = ToyFS()
    assert fs.fsstat()['blocks_used'] == 1
    assert fs.check()
    fs.mkdir('/docs')
    assert fs.check()
    fs.write('/docs/a.txt', b'hello')
    assert fs.check()
    fs.write('/notes.txt', b'x' * 600)
    assert fs.stat('/notes.txt')['blocks'] == [22, 23, 24]
    assert fs.stat('/notes.txt')['inode'] == 3
    assert fs.fsstat() == {'inodes_used': 4, 'inodes_free': 60,
                           'blocks_used': 6, 'blocks_free': 231, 'files': 2, 'dirs': 2}
    assert fs.ls('/') == [('docs/', 0), ('notes.txt', 600)]
    assert fs.read('//docs/a.txt/') == b'hello'
    assert fs.check()
    fails(fs, 'exists', fs.mkdir, '/docs')
    fails(fs, 'not found', fs.read, '/nope')
    fails(fs, 'not found', fs.write, '/missing/a', b'x')
    fails(fs, 'not a directory', fs.mkdir, '/notes.txt/a')
    fails(fs, 'directory not empty', fs.rm, '/docs')
    fails(fs, 'not a file', fs.write, '/docs', b'x')
    fails(fs, 'invalid name', fs.mkdir, '/' + 'x' * 29)
    fs.rm('/docs/a.txt')
    assert fs.fsstat()['blocks_used'] == 5
    assert fs.check()
    fs.write('/big.bin', b'z' * 3000)
    assert fs.stat('/big.bin')['inode'] == 2
    assert fs.stat('/big.bin')['blocks'][0] == 21
    assert fs.stat('/big.bin')['total_blocks'] == 13
    assert fs.fsstat()['blocks_used'] == 18
    assert fs.check()
    print('Lecture example and required path errors passed.')

    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, 'disk.img')
        fs.save(path)
        loaded = ToyFS(path)
        assert loaded.disk == fs.disk and loaded.fsstat() == fs.fsstat()
        assert loaded.read('/notes.txt') == b'x' * 600
        assert loaded.read('/big.bin') == b'z' * 3000
        assert loaded.check()
        bad = os.path.join(folder, 'bad.img')
        with open(bad, 'wb') as f:
            f.write(b'bad')
        fails(loaded, 'invalid image size', loaded.load, bad)
    print('Save/load round trip passed.')

    fs = ToyFS()
    for size, count in [(0, 0), (256, 1), (257, 2), (2560, 10),
                        (2561, 12), (18944, 75)]:
        data = b'a' * size
        fs.write('/file', data)
        assert fs.stat('/file')['total_blocks'] == count
        assert fs.read('/file') == data
        assert fs.check()
    fails(fs, 'file too large', fs.write, '/file', b'a' * 18945)
    fs.rm('/file')
    assert fs.fsstat()['blocks_used'] == 1 and fs.check()
    print('All file-size boundaries and overwrites passed.')

    fs = ToyFS()
    for i in range(9):
        fs.write('/f' + str(i), b'x')
        assert fs.check()
    assert fs.stat('/')['total_blocks'] == 2
    assert fs.fsstat()['inodes_used'] == 10
    assert fs.fsstat()['blocks_used'] == 11
    for i in range(9, 63):
        fs.write('/f' + str(i), b'')
        assert fs.check()
    fails(fs, 'no free inodes', fs.mkdir, '/extra')
    print('Directory growth and inode exhaustion passed.')

    fs = ToyFS()
    for i in range(3):
        fs.write('/big' + str(i), b'x' * 18944)
        assert fs.check()
    fs.write('/last', b'y' * 2560)
    assert fs.check()
    fails(fs, 'disk full', fs.write, '/new', b'z' * 257)
    fails(fs, 'disk full', fs.write, '/last', b'z' * 3000)
    assert fs.read('/last') == b'y' * 2560
    fs.rm('/big0')
    assert fs.check()
    fs.write('/new', b'z' * 257)
    assert fs.check()
    for name in ['/big1', '/big2', '/last', '/new']:
        fs.rm(name)
        assert fs.check()
    assert fs.fsstat()['blocks_used'] == 1
    for i in range(20):
        fs.mkdir('/temp')
        assert fs.check()
        fs.write('/temp/file', b'x' * 3000)
        assert fs.check()
        fs.rm('/temp/file')
        assert fs.check()
        fs.rm('/temp')
        assert fs.check()
        assert fs.fsstat()['blocks_used'] == 1
    print('Disk full, unchanged failed writes and repeated reuse passed.')
    print('All ToyFS tests passed.')


if __name__ == '__main__':
    run_tests()
