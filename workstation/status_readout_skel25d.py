"""Status endpoint for the skeleton depth batch."""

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
        alive = str(root / 'launch_readout_skel25d.sh').encode() in Path(f'/proc/{pid}/cmdline').read_bytes().split(b'\0')
    except FileNotFoundError:
        alive = False
    phases = [read(path.stem) for path in root.glob('phase.*.json')]
    phases = [phase for phase in phases if phase['attempt'] == attempt]
    failures = [read(path.stem) for path in root.glob('failure.*.json')]
    failure = next((row for row in failures if row['attempt'] == attempt), None)
    waiting = [row for row in phases if row['stage'] == 'waiting']
    running = [row for row in phases if row['stage'] not in ('waiting', 'complete')]
    cases = []
    for flat in ('ann_430225_lower_right_region', 'ann_477320_arm'):
        output = root / 'outputs/stage1' / flat
        cases.append(dict(case=flat, generated=len(list((output / 'runs').glob('*/complete.json'))),
                          evaluated=(output / 'pose_complete.json').is_file()))
    state = ('complete' if read('complete') else 'failed' if failure and not alive else 'queued' if not launch
             else 'stopped' if not alive else 'queued' if waiting and not running else 'running')
    return dict(checked_epoch=time.time(), state=state, pid=pid, total=24, cases=cases,
                generated=sum(case['generated'] for case in cases), waiting=waiting, running=running, failure=failure,
                training={name: read(f'{name}/progress') for name in ('S25a', 'S25b')},
                evaluation=read('evaluation_progress'))


if __name__ == '__main__':
    print('BATCH_STATUS ' + json.dumps(status(Path(sys.argv[1]).resolve())))
