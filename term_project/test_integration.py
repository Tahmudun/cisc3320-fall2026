import os
from pathlib import Path
import subprocess
import sys
import tempfile

from toyfs import ToyFS


def run_shell(image, commands):
    env = dict(os.environ, PYSHELL_IMAGE=str(image))
    result = subprocess.run([sys.executable, str(Path(__file__).with_name('pyshell.py'))],
                            input='\n'.join(commands) + '\n', text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            env=env, timeout=30)
    print(result.stdout)
    assert result.returncode == 0, result.returncode
    return result.stdout


def main():
    with tempfile.TemporaryDirectory() as directory:
        image = Path(directory) / 'test.img'
        first = run_shell(image, ['fs mkdir /demo', 'fs write /demo/note Hello from disk',
                                  'fs cat /demo/note', 'alias greet echo Alias survived',
                                  'policy rr', 'submit echo scheduled-proof', 'run',
                                  'memmap', 'fs check', 'exit'])
        assert 'Hello from disk' in first
        assert 'File system consistent.' in first
        assert 'scheduled-proof' in first
        second = run_shell(image, ['greet', 'history', 'joblogs', 'fs cat /demo/note',
                                   'fs ls /demo', 'fs stat /demo/note', 'fsstat',
                                   'fs rm /demo/note', 'fs check', 'exit'])
        assert 'Alias survived' in second
        assert 'Hello from disk' in second
        assert 'scheduled-proof' in second and 'turnaround=' in second
        disk = ToyFS(str(image))
        assert b'greet' in disk.read('/system/aliases')
        assert b'fs mkdir /demo' in disk.read('/system/history')
        assert b'scheduled-proof' in disk.read('/system/joblogs')
        assert disk.ls('/demo') == []
        assert disk.check()
        print('Integration and restart persistence tests passed.')


if __name__ == '__main__':
    main()
