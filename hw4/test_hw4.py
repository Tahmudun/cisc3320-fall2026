import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def check(script, workers, capacity):
    result = subprocess.run([sys.executable, str(ROOT / script),
                             '--producers', str(workers), '--consumers', str(workers),
                             '--capacity', str(capacity), '--quiet'],
                            capture_output=True, text=True, timeout=15, check=True)
    expected = workers * 10
    assert f'produced={expected}, consumed={expected}' in result.stdout
    assert '0 items left' in result.stdout
    assert 'every item consumed once' in result.stdout


if __name__ == '__main__':
    for script in ('threaded.py', 'processes.py'):
        check(script, 1, 1)
        print(f'{script}: 1 producer, 1 consumer, capacity 1 passed', flush=True)
        for i in range(20):
            check(script, 3, 1 + i % 2)
        print(f'{script}: 20/20 runs with 3 producers, 3 consumers, capacity 1 or 2 passed', flush=True)
