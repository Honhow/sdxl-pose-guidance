"""Read a batch status on the workstation (incl. staged dose study)."""

from collections import deque
from pathlib import Path
import json
import subprocess
import sys
import time


def read(path):
    try:
        return json.loads(path.read_text())
    except FileNotFoundError:
        return None


def tail(path):
    if not path.is_file():
        return []
    with path.open(errors='replace') as stream:
        return [line.rstrip() for line in deque(stream, maxlen=8)]


root = Path(sys.argv[1])
launch = read(root / 'launch.json')
pid = launch['pid']
try:
    command = (Path('/proc') / str(pid) / 'cmdline').read_bytes().split(b'\0')
except FileNotFoundError:
    command = []
alive = str(root / 'batch.py').encode() in command and b'--wait-and-run' in command
completion = read(root / 'complete.json')
failure = read(root / 'failure.json')
running = read(root / 'running.json')
waiting = read(root / 'waiting.json')
cases = []
stages = launch.get('dose_stages') or [None]
for index, stage in enumerate(stages, 1):
    for name in launch['cases']:
        tag = name.replace('/', '_')
        prefix = f'stage{index}_' if stage else ''
        case = root / 'outputs' / (f'stage{index}' if stage else '') / tag
        cases.append(dict(case=(f'stage{index}/' if stage else '') + name, groups=stage,
                          generated=len(list((case / 'runs').glob('*/complete.json'))),
                          evaluated=(case / 'pose_complete.json').is_file(),
                          generation_log=tail(root / f'{prefix}{tag}.generation.log'),
                          evaluation_log=tail(root / f'{prefix}{tag}.pose.log'),
                          failure=read(case / 'failure.json') or read(case / 'pose_failure.json')))
if completion:
    state = 'complete'
elif failure or any(case['failure'] for case in cases):
    state = 'failed'
elif not alive:
    state = 'stopped'
elif running:
    state = 'running'
else:
    state = 'queued'
gpus = subprocess.run(['nvidia-smi', '--query-gpu=index,memory.free', '--format=csv,noheader,nounits'],
                      capture_output=True, text=True)
print('BATCH_STATUS ' + json.dumps(dict(checked_epoch=time.time(), state=state, pid=pid,
      generated=sum(case['generated'] for case in cases), total=launch['trajectories'],
      cases=cases, running=running, waiting=waiting, failure=failure,
      training=read(root / 'training_progress.json'), training_log=tail(root / 'training.log'),
      gpu_free_mib=gpus.stdout.splitlines() if gpus.returncode == 0 else None)), flush=True)
