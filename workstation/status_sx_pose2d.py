"""Batch status for remote_status.ps1 and watch_batch.ps1."""
import json
from pathlib import Path
import sys
import time

from sx_pose2d import CASES, GROUPS, PHASES, SEEDS, output


def status(root):
    def read(name):
        path = root / (name + '.json')
        return json.loads(path.read_text(encoding='utf-8')) if path.is_file() else None

    launch = read('launch') or {}
    pid = launch.get('pid')
    try:
        command = Path(f'/proc/{pid}/cmdline').read_bytes().split(b'\0')
        alive = str(root / 'launch_sx_pose2d.sh').encode() in command
    except FileNotFoundError:
        alive = False
    workers = [row for gpu in (0, 1) if (row := read(f'gpu{gpu}'))]
    waiting = [row for row in workers if row['stage'] == 'waiting']
    running = [row for row in workers if row['stage'] in ('generation', 'openpose')]
    worker_failures = [row for gpu in (0, 1) if (row := read(f'failure.gpu{gpu}'))]
    failure = read('failure') or (worker_failures[0] if worker_failures and not alive else None)
    cases = []
    for case in CASES:
        runs = [output(root, case, label) for label in GROUPS]
        generated = sum(len(list((run / 'runs').glob('*/complete.json'))) for run in runs)
        cases.append(dict(case=case, generated=generated, evaluated=all((run / 'pose_complete.json').is_file()
                                                                       for run in runs),
                          failure=next((row for row in worker_failures if row['case'] == case), None)))
    state = ('complete' if read('complete') else 'failed' if failure else 'queued' if not launch
             else 'stopped' if not alive else 'queued' if waiting and not running else 'running')
    return dict(checked_epoch=time.time(), state=state, pid=pid, total=len(cases) * len(GROUPS) * len(SEEDS),
                generated=sum(case['generated'] for case in cases), cases=cases, failure=failure,
                waiting=waiting, running=running,
                completed_phases=[row for phase in PHASES if (row := read(f'stage_{phase}_complete'))])


if __name__ == '__main__':
    print('BATCH_STATUS ' + json.dumps(status(Path(sys.argv[1]).resolve())))
