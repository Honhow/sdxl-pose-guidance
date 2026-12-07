"""Report readiness, training and trajectory counts for both workstations."""

import json
from pathlib import Path
import sys
import time


def status(root):
    def read(name):
        path = root / (name + '.json')
        return json.loads(path.read_text(encoding='utf-8')) if path.is_file() else {}

    launch = read('launch')
    attempt, pid = launch.get('attempt'), launch.get('pid')
    try:
        command = Path(f'/proc/{pid}/cmdline').read_bytes().split(b'\0')
        alive = str(root / 'launch_readout_nocontext.sh').encode() in command
    except FileNotFoundError:
        alive = False
    phases = [read(path.stem) for path in root.glob('phase.*.json')]
    phases = [phase for phase in phases if phase['attempt'] == attempt]
    failures = [read(path.stem) for path in root.glob('failure.*.json')]
    failure = next((row for row in failures if row['attempt'] == attempt), None)
    waiting = [row for row in phases if row['stage'] in ('waiting', 'waiting_for_base_checkpoints')]
    running = [row for row in phases if row not in waiting and row['stage'] != 'complete']
    cases = []
    for flat in ('ann_430225_lower_right_region', 'ann_477320_arm'):
        output = root / 'outputs/stage1' / flat
        cases.append(dict(case=flat, generated=len(list((output / 'runs').glob('*/complete.json'))),
                          evaluated=(output / 'pose_complete.json').is_file()))
    base = launch.get('host') == 'ws1'
    finished = (root / 'base_heads.sha256').is_file() if base else bool(read('complete'))
    state = ('complete' if finished else 'failed' if failure and not alive else 'queued' if not launch
             else 'stopped' if not alive else 'queued' if waiting and not running else 'running')
    return dict(checked_epoch=time.time(), state=state, pid=pid, total=0 if base else 36, cases=cases,
                generated=sum(case['generated'] for case in cases), waiting=waiting, running=running, failure=failure,
                training={name: read(f'{name}/progress') for name in ('S25aF', 'S25bF', 'S25aB', 'S25bB')},
                training_export=(root / 'training_inputs.sha256').is_file(),
                training_verified=(root / 'training_inputs_verified.json').is_file(),
                base_verified=(root / 'base_transfer_complete.json').is_file(), evaluation=read('evaluation_progress'))


if __name__ == '__main__':
    print('BATCH_STATUS ' + json.dumps(status(Path(sys.argv[1]).resolve())))
