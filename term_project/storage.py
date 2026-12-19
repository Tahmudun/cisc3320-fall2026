import json
import os
from pathlib import Path
import shlex

from toyfs import ToyFS, FSError


SYSTEM = '/system'
HISTORY = SYSTEM + '/history'
ALIASES = SYSTEM + '/aliases'
JOBLOG = SYSTEM + '/joblogs'
LOG_LIMIT = 4096
RESERVED = set('cd exit jobs fg bg kill help submit queue policy run stats memstat alloc free memmap fs fsstat history alias unalias joblogs'.split())


class ShellStorage:
    def __init__(self, image_path):
        self.image = Path(image_path).expanduser().resolve()
        self.fs = ToyFS(str(self.image))
        try:
            entry = self.fs.stat(SYSTEM)
        except FSError as error:
            if str(error) != 'not found':
                raise
            self.fs.mkdir(SYSTEM)
        else:
            if entry['type'] != 'directory':
                raise FSError('/system must be a directory')
        for path, initial in ((HISTORY, b''), (ALIASES, b'{}'), (JOBLOG, b'')):
            try:
                self.fs.read(path)
            except FSError as error:
                if str(error) != 'not found':
                    raise
                self.fs.write(path, initial)
        self.aliases = json.loads(self.fs.read(ALIASES).decode('utf-8'))
        self.save()

    def save(self):
        # Replace the old disk image only after a complete new image is written.
        temp = self.image.with_name(self.image.name + '.tmp')
        self.fs.save(str(temp))
        os.replace(temp, self.image)

    def _append(self, path, line):
        line = line.replace('\n', ' ')
        entry = line.encode('utf-8')[:LOG_LIMIT - 1].decode('utf-8', errors='ignore')
        lines = self.fs.read(path).decode('utf-8').splitlines()
        lines.append(entry)
        while len(('\n'.join(lines) + '\n').encode('utf-8')) > LOG_LIMIT:
            lines.pop(0)
        self.fs.write(path, ('\n'.join(lines) + '\n').encode('utf-8'))

    def record_history(self, line):
        try:
            self._append(HISTORY, line)
            self.save()
        except (FSError, OSError) as error:
            print(f'History: {error}')

    def record_jobs(self, jobs):
        try:
            for job in jobs:
                result = job.error if job.error is not None else job.returncode
                self._append(JOBLOG, f'{job.job_id}: {shlex.join(job.args)} | wait={job.wait:.3f}s turnaround={job.turnaround:.3f}s slices={job.slices} exit={result}')
            self.save()
        except (FSError, OSError) as error:
            print(f'Job log: {error}')

    def expand_alias(self, args):
        if args[0] in self.aliases:
            return self.aliases[args[0]] + args[1:]
        return args

    def _save_aliases(self, updated):
        self.fs.write(ALIASES, json.dumps(updated).encode('utf-8'))
        self.save()
        self.aliases = updated

    def handle(self, args):
        cmd = args[0]
        try:
            if cmd == 'history' or cmd == 'joblogs':
                path = HISTORY if cmd == 'history' else JOBLOG
                print(self.fs.read(path).decode('utf-8').rstrip())
            elif cmd == 'alias':
                if len(args) == 1:
                    for name, value in sorted(self.aliases.items()):
                        print(f'{name} = {shlex.join(value)}')
                elif len(args) >= 3:
                    name = args[1]
                    if not name.isidentifier() or name in RESERVED:
                        raise ValueError('invalid or reserved alias name')
                    updated = dict(self.aliases)
                    updated[name] = args[2:]
                    self._save_aliases(updated)
                    print(f'Alias saved: {name}')
                else:
                    print('Usage: alias name command [arguments]')
            elif cmd == 'unalias':
                if len(args) != 2 or args[1] not in self.aliases:
                    print('Usage: unalias existing_name')
                else:
                    updated = dict(self.aliases)
                    del updated[args[1]]
                    self._save_aliases(updated)
            elif cmd == 'fsstat':
                self._fs_command(['fsstat'])
            elif cmd == 'fs':
                self._fs_command(args[1:])
            else:
                return False
        except (FSError, OSError, ValueError) as error:
            print(f'File system: {error}')
        return True

    def _fs_command(self, args):
        if not args:
            print('Usage: fs mkdir|ls|write|cat|rm|stat|fsstat|check [path] [text]')
            return
        cmd = args[0]
        if cmd in ('mkdir', 'write', 'rm') and len(args) >= 2:
            parts = [part for part in args[1].split('/') if part]
            if parts and parts[0] == 'system':
                raise FSError('/system is reserved for shell data')
        if cmd == 'mkdir' and len(args) == 2:
            self.fs.mkdir(args[1])
            self.save()
        elif cmd == 'write' and len(args) >= 2:
            self.fs.write(args[1], ' '.join(args[2:]).encode('utf-8'))
            self.save()
        elif cmd == 'rm' and len(args) == 2:
            self.fs.rm(args[1])
            self.save()
        elif cmd == 'ls' and len(args) <= 2:
            for name, size in self.fs.ls(args[1] if len(args) == 2 else '/'):
                print(f'{name:20} {size}')
        elif cmd == 'cat' and len(args) == 2:
            print(self.fs.read(args[1]).decode('utf-8', errors='replace'))
        elif cmd == 'stat' and len(args) == 2:
            for key, value in self.fs.stat(args[1]).items():
                print(f'{key}: {value}')
        elif cmd == 'fsstat' and len(args) == 1:
            for key, value in self.fs.fsstat().items():
                print(f'{key}: {value}')
        elif cmd == 'check' and len(args) == 1:
            self.fs.check()
            print('File system consistent.')
        else:
            print('Invalid fs command or arguments.')


storage = ShellStorage(os.environ.get('PYSHELL_IMAGE', str(Path(__file__).with_name('pyshell.img'))))
