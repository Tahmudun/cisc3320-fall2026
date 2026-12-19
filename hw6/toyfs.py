import os
import struct
import threading

BLOCK_SIZE = 256
NUM_BLOCKS = 256
NUM_INODES = 64
INODE_SIZE = 64
INODE_BITMAP = 1
DATA_BITMAP = 2
INODE_TABLE = 3
DATA_START = 19
MAX_SIZE = 74 * BLOCK_SIZE


class FSError(Exception):
    pass


class ToyFS:
    def __init__(self, image_path=None):
        self.lock = threading.Lock()
        self.disk = bytearray(NUM_BLOCKS * BLOCK_SIZE)
        if image_path is not None and os.path.exists(image_path):
            self.load(image_path)
        else:
            self.mkfs()

    def mkfs(self):
        with self.lock:
            self.disk = bytearray(NUM_BLOCKS * BLOCK_SIZE)
            struct.pack_into('<7I', self.disk, 0, BLOCK_SIZE, NUM_BLOCKS,
                             NUM_INODES, INODE_BITMAP, DATA_BITMAP,
                             INODE_TABLE, DATA_START)
            for n in range(DATA_START):
                self._set_bit(DATA_BITMAP, n, True)
            root = self._alloc_inode()
            block = self._alloc_block()
            self._put_inode(root, 2, 0, [block])

    def _bit(self, bitmap, n):
        offset = bitmap * BLOCK_SIZE + n // 8
        return bool(self.disk[offset] & (1 << (n % 8)))

    def _set_bit(self, bitmap, n, used):
        offset = bitmap * BLOCK_SIZE + n // 8
        mask = 1 << (n % 8)
        if used:
            self.disk[offset] |= mask
        else:
            self.disk[offset] &= 255 ^ mask

    def _alloc_inode(self):
        for n in range(NUM_INODES):
            if not self._bit(INODE_BITMAP, n):
                self._set_bit(INODE_BITMAP, n, True)
                return n
        raise FSError('no free inodes')

    def _alloc_block(self):
        for n in range(DATA_START, NUM_BLOCKS):
            if not self._bit(DATA_BITMAP, n):
                self._set_bit(DATA_BITMAP, n, True)
                start = n * BLOCK_SIZE
                self.disk[start:start + BLOCK_SIZE] = bytes(BLOCK_SIZE)
                return n
        raise FSError('disk full')

    def _free_block(self, n):
        self._set_bit(DATA_BITMAP, n, False)

    def _inode(self, n):
        offset = INODE_TABLE * BLOCK_SIZE + n * INODE_SIZE
        fields = struct.unpack_from('<BI10II', self.disk, offset)
        kind, size = fields[:2]
        direct = [p for p in fields[2:12] if p != 0]
        return kind, size, direct, fields[12]

    def _put_inode(self, n, kind, size, direct, indirect=0):
        offset = INODE_TABLE * BLOCK_SIZE + n * INODE_SIZE
        pointers = direct + [0] * (10 - len(direct))
        self.disk[offset:offset + INODE_SIZE] = bytes(INODE_SIZE)
        struct.pack_into('<BI10II', self.disk, offset,
                         kind, size, *pointers, indirect)

    def _blocks(self, n):
        kind, size, direct, indirect = self._inode(n)
        if indirect:
            extra = struct.unpack_from('<64I', self.disk, indirect * BLOCK_SIZE)
            direct.extend(p for p in extra if p != 0)
        return direct, indirect

    def _slots(self, n):
        kind, size, blocks, indirect = self._inode(n)
        if kind != 2:
            raise FSError('not a directory')
        for block in blocks:
            start = block * BLOCK_SIZE
            for offset in range(start, start + BLOCK_SIZE, 32):
                name, child = struct.unpack_from('<28sI', self.disk, offset)
                yield offset, name.rstrip(b'\x00'), child

    def _lookup(self, n, name):
        for offset, entry, child in self._slots(n):
            if entry == name:
                return child
        return None

    def _parts(self, path):
        if not path.startswith('/'):
            raise FSError('absolute path required')
        parts = []
        for part in path.split('/'):
            if not part:
                continue
            name = part.encode('utf-8')
            if len(name) > 28 or b'\x00' in name:
                raise FSError('invalid name (maximum 28 bytes)')
            if part in ('.', '..'):
                raise FSError('relative path components not supported')
            parts.append(name)
        return parts

    def _resolve(self, parts):
        n = 0
        for name in parts:
            child = self._lookup(n, name)
            if child is None:
                raise FSError('not found')
            n = child
        return n

    def _parent(self, path):
        parts = self._parts(path)
        if not parts:
            raise FSError('cannot modify root directory')
        parent = self._resolve(parts[:-1])
        if self._inode(parent)[0] != 2:
            raise FSError('not a directory')
        return parent, parts[-1]

    def _free_counts(self):
        inodes = sum(not self._bit(INODE_BITMAP, n) for n in range(NUM_INODES))
        blocks = sum(not self._bit(DATA_BITMAP, n) for n in range(DATA_START, NUM_BLOCKS))
        return inodes, blocks

    def _entry_space(self, parent):
        for offset, name, child in self._slots(parent):
            if not name:
                return 0
        if len(self._inode(parent)[2]) == 10:
            raise FSError('directory full')
        return 1

    def _check_space(self, inodes, blocks):
        free_inodes, free_blocks = self._free_counts()
        if inodes > free_inodes:
            raise FSError('no free inodes')
        if blocks > free_blocks:
            raise FSError('disk full')

    def _add_entry(self, parent, name, child):
        kind, size, direct, indirect = self._inode(parent)
        offset = None
        for pos, entry, number in self._slots(parent):
            if not entry:
                offset = pos
                break
        if offset is None:
            block = self._alloc_block()
            direct.append(block)
            offset = block * BLOCK_SIZE
        struct.pack_into('<28sI', self.disk, offset, name, child)
        self._put_inode(parent, kind, size + 32, direct)

    def _remove_entry(self, parent, name):
        kind, size, direct, indirect = self._inode(parent)
        for offset, entry, child in self._slots(parent):
            if entry == name:
                self.disk[offset:offset + 32] = bytes(32)
                self._put_inode(parent, kind, size - 32, direct)
                return

    def _release_blocks(self, n):
        blocks, indirect = self._blocks(n)
        for block in blocks:
            self._free_block(block)
        if indirect:
            self._free_block(indirect)

    def mkdir(self, path):
        with self.lock:
            parent, name = self._parent(path)
            if self._lookup(parent, name) is not None:
                raise FSError('exists')
            self._check_space(1, 1 + self._entry_space(parent))
            n = self._alloc_inode()
            self._put_inode(n, 2, 0, [self._alloc_block()])
            self._add_entry(parent, name, n)
            return n

    def write(self, path, data):
        with self.lock:
            if not isinstance(data, bytes):
                raise FSError('write expects bytes')
            if len(data) > MAX_SIZE:
                raise FSError('file too large')
            parent, name = self._parent(path)
            n = self._lookup(parent, name)
            count = (len(data) + BLOCK_SIZE - 1) // BLOCK_SIZE
            needed = count + (count > 10)
            new = n is None
            if new:
                self._check_space(1, needed + self._entry_space(parent))
                n = self._alloc_inode()
            else:
                if self._inode(n)[0] != 1:
                    raise FSError('not a file')
                old, pointer = self._blocks(n)
                # Old blocks can be reused, but check before freeing anything.
                self._check_space(0, needed - len(old) - bool(pointer))
                self._release_blocks(n)
            blocks = []
            for i in range(count):
                block = self._alloc_block()
                blocks.append(block)
                chunk = data[i * BLOCK_SIZE:(i + 1) * BLOCK_SIZE]
                start = block * BLOCK_SIZE
                self.disk[start:start + len(chunk)] = chunk
            indirect = 0
            if count > 10:
                indirect = self._alloc_block()
                extra = blocks[10:]
                struct.pack_into('<64I', self.disk, indirect * BLOCK_SIZE,
                                 *(extra + [0] * (64 - len(extra))))
            self._put_inode(n, 1, len(data), blocks[:10], indirect)
            if new:
                self._add_entry(parent, name, n)
            return n

    def read(self, path):
        with self.lock:
            n = self._resolve(self._parts(path))
            kind, size, direct, indirect = self._inode(n)
            if kind != 1:
                raise FSError('not a file')
            blocks, pointer = self._blocks(n)
            data = bytearray()
            for block in blocks:
                start = block * BLOCK_SIZE
                data.extend(self.disk[start:start + BLOCK_SIZE])
            return bytes(data[:size])

    def rm(self, path):
        with self.lock:
            parent, name = self._parent(path)
            n = self._lookup(parent, name)
            if n is None:
                raise FSError('not found')
            if self._inode(n)[0] == 2:
                if any(entry for offset, entry, child in self._slots(n)):
                    raise FSError('directory not empty')
            self._release_blocks(n)
            self._put_inode(n, 0, 0, [])
            self._set_bit(INODE_BITMAP, n, False)
            self._remove_entry(parent, name)

    def ls(self, path):
        with self.lock:
            n = self._resolve(self._parts(path))
            entries = []
            for offset, name, child in self._slots(n):
                if name:
                    kind, size, direct, indirect = self._inode(child)
                    text = name.decode('utf-8')
                    entries.append((text + '/', 0) if kind == 2 else (text, size))
            return entries

    def stat(self, path):
        with self.lock:
            n = self._resolve(self._parts(path))
            kind, size, direct, indirect = self._inode(n)
            blocks, pointer = self._blocks(n)
            return {'inode': n, 'type': 'file' if kind == 1 else 'directory',
                    'size': size, 'blocks': blocks, 'indirect': pointer,
                    'total_blocks': len(blocks) + bool(pointer)}

    def fsstat(self):
        with self.lock:
            free_inodes, free_blocks = self._free_counts()
            files = dirs = 0
            for n in range(NUM_INODES):
                if self._bit(INODE_BITMAP, n):
                    kind = self._inode(n)[0]
                    files += kind == 1
                    dirs += kind == 2
            return {'inodes_used': NUM_INODES - free_inodes, 'inodes_free': free_inodes,
                    'blocks_used': NUM_BLOCKS - DATA_START - free_blocks,
                    'blocks_free': free_blocks, 'files': files, 'dirs': dirs}

    def save(self, image_path):
        with self.lock:
            with open(image_path, 'wb') as f:
                f.write(self.disk)

    def load(self, image_path):
        with self.lock:
            with open(image_path, 'rb') as f:
                data = bytearray(f.read())
            if len(data) != NUM_BLOCKS * BLOCK_SIZE:
                raise FSError('invalid image size; reformat or choose another image')
            if struct.unpack_from('<7I', data, 0) != (BLOCK_SIZE, NUM_BLOCKS,
                    NUM_INODES, INODE_BITMAP, DATA_BITMAP, INODE_TABLE, DATA_START):
                raise FSError('invalid superblock; reformat or choose another image')
            self.disk = data

    def check(self):
        with self.lock:
            # Metadata is reserved and every other marked block needs an owner.
            reached = set(range(DATA_START))
            for n in range(NUM_INODES):
                if not self._bit(INODE_BITMAP, n):
                    continue
                kind, size, direct, pointer = self._inode(n)
                assert kind in (1, 2)
                blocks, pointer = self._blocks(n)
                if kind == 1:
                    assert len(blocks) == (size + BLOCK_SIZE - 1) // BLOCK_SIZE
                    assert bool(pointer) == (len(blocks) > 10)
                else:
                    assert blocks and not pointer
                    assert size == 32 * sum(bool(name) for pos, name, child in self._slots(n))
                    for pos, name, child in self._slots(n):
                        if name:
                            assert child < NUM_INODES and self._bit(INODE_BITMAP, child)
                if pointer:
                    blocks.append(pointer)
                for block in blocks:
                    assert DATA_START <= block < NUM_BLOCKS
                    assert block not in reached, 'block shared by multiple inodes'
                    reached.add(block)
            marked = {n for n in range(NUM_BLOCKS) if self._bit(DATA_BITMAP, n)}
            assert reached == marked, 'bitmap does not match allocated blocks'
            assert self._bit(INODE_BITMAP, 0) and self._inode(0)[0] == 2
            return True


def main():
    import sys
    image = sys.argv[1] if len(sys.argv) > 1 else 'disk.img'
    try:
        fs = ToyFS(image)
    except (FSError, OSError) as e:
        print('error:', e)
        print('Use a new image name to start with a blank disk.')
        return
    while True:
        try:
            line = input('fs> ').strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not line:
            continue
        parts = line.split(maxsplit=2)
        cmd = parts[0]
        try:
            if cmd == 'exit' and len(parts) == 1:
                break
            elif cmd == 'mkdir' and len(parts) == 2:
                fs.mkdir(parts[1])
            elif cmd == 'write' and len(parts) >= 2:
                fs.write(parts[1], (parts[2] if len(parts) == 3 else '').encode())
            elif cmd == 'cat' and len(parts) == 2:
                print(fs.read(parts[1]).decode('utf-8', errors='replace'))
            elif cmd == 'rm' and len(parts) == 2:
                fs.rm(parts[1])
            elif cmd == 'ls' and len(parts) == 2:
                for name, size in fs.ls(parts[1]):
                    print(f'{name:20} {size}')
            elif cmd == 'stat' and len(parts) == 2:
                s = fs.stat(parts[1])
                print(f"inode {s['inode']}  {s['type']}  size {s['size']}  blocks {s['blocks']}")
                if s['indirect']:
                    print(f"pointer block {s['indirect']}  total blocks {s['total_blocks']}")
            elif cmd == 'fsstat' and len(parts) == 1:
                s = fs.fsstat()
                print(f"inodes {s['inodes_used']}/64 used  {s['inodes_free']} free  "
                      f"data blocks {s['blocks_used']}/237 used  {s['blocks_free']} free  "
                      f"files {s['files']}  dirs {s['dirs']}")
            elif cmd in ('save', 'load') and len(parts) <= 2:
                target = parts[1] if len(parts) == 2 else image
                if cmd == 'save':
                    fs.save(target)
                else:
                    fs.load(target)
                image = target
                print(cmd + ' complete:', target)
            elif cmd == 'check' and len(parts) == 1:
                fs.check()
                print('consistent')
            else:
                print('commands: mkdir, ls, write, cat, rm, stat, fsstat, save, load, check, exit')
        except (FSError, OSError) as e:
            print('error:', e)
    try:
        fs.save(image)
    except OSError as e:
        print('error saving image:', e)


if __name__ == '__main__':
    main()
