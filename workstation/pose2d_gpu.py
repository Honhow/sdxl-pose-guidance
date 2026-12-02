"""Reserve GPUs the legacy v1 launcher can still claim without a lock."""

import json
from pathlib import Path
import sys


def legacy_reservation(batch, proc=Path('/proc')):
    if (batch / 'complete.json').is_file() or (batch / 'failure.json').is_file():
        return None
    try:
        launch = json.loads((batch / 'launch.json').read_text())
        command = (proc / str(int(launch['pid'])) / 'cmdline').read_bytes().split(b'\0')
        if str(batch / 'launch_kp25d.sh').encode() not in command:
            return None
    except FileNotFoundError:
        return None
    for name in ('waiting.json', 'evaluation.gpu_wait.json', 'training.gpu_wait.json'):
        path = batch / name
        if path.is_file():
            try:
                requested = json.loads(path.read_text()).get('requested_gpu', -1)
            except FileNotFoundError:
                continue
            if requested >= 0:
                return requested
    try:
        running = json.loads((batch / 'running.json').read_text())
    except FileNotFoundError:
        running = {}
    if running.get('stage') == 'evaluation' and 'gpu' in running:
        return int(running['gpu'])
    # An automatic v1 launcher may choose either card when it starts evaluation.
    return 'all'


if __name__ == '__main__':
    reserved = legacy_reservation(Path(sys.argv[1]).resolve())
    if reserved is not None:
        print(reserved)
