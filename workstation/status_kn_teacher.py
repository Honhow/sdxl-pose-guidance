"""Batch status for remote_status.ps1 and watch_batch.ps1."""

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
        alive = str(root / 'launch_kn_teacher.sh').encode() in command
    except FileNotFoundError:
        alive = False
    workers = [row for gpu in (0, 1) if (row := read(f'gpu{gpu}')) and row['attempt'] == attempt]
    failures = [row for name in ('failure.gpu0', 'failure.gpu1', 'failure')
                if (row := read(name)) and row['attempt'] == attempt]
    waiting = [row for row in workers if row['stage'] == 'waiting']
    running = [row for row in workers if row['stage'] not in ('waiting', 'teacher_ready', 'complete')]
    cases = []
    for case in ('ann_430225/lower_right_region', 'ann_477320/arm'):
        output = root / 'outputs/stage1' / case.replace('/', '_')
        cases.append(dict(case=case, generated=len(list((output / 'runs').glob('*/complete.json'))),
                          evaluated=(output / 'pose_complete.json').is_file(),
                          failure=next((row for row in failures if row.get('case') == case), None)))
    state = ('complete' if read('complete') else 'failed' if failures and not alive else 'queued' if not launch
             else 'stopped' if not alive else 'queued' if waiting and not running else 'running')
    return dict(checked_epoch=time.time(), state=state, pid=pid, total=20, cases=cases,
                stage_teacher_complete=(root / 'stage_teacher_complete.json').is_file(),
                generated=sum(case['generated'] for case in cases), waiting=waiting, running=running,
                failure=failures[0] if failures else None)


if __name__ == '__main__':
    print('BATCH_STATUS ' + json.dumps(status(Path(sys.argv[1]).resolve())))
