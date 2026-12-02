"""Status endpoint for remote_status.ps1 and watch_batch.ps1."""

import json
from pathlib import Path
import sys
import time


def status(root):
    def read(name):
        path = root / (name + '.json')
        return json.loads(path.read_text()) if path.is_file() else None

    launch = read('launch') or {}
    pid = launch.get('pid')
    try:
        alive = str(root / 'launch_pose2d.sh').encode() in Path(f'/proc/{pid}/cmdline').read_bytes().split(b'\0')
    except FileNotFoundError:
        alive = False
    markers = [('preflight', 'preflight_complete'), ('training.P2b', 'P2b/complete'),
               ('training.P2f', 'P2f/complete'), ('evaluation', 'evaluation_complete'),
               ('guidance', 'guidance_complete')]
    pending = [phase for phase, marker in markers if not read(marker)]
    waiting = [read('waiting.' + phase) for phase in pending if read('waiting.' + phase)]
    running = [read('running.' + phase) for phase in pending if read('running.' + phase)]
    failure = read('failure') or read('failure.P2b') or read('failure.P2f')
    state = ('complete' if read('complete') else 'failed' if failure else 'queued' if not launch
             else 'stopped' if not alive else 'queued' if waiting and not running else 'running')
    cases = [dict(case=phase, generated=int(phase not in pending), evaluated=(phase not in pending))
             for phase, _ in markers]
    return dict(checked_epoch=time.time(), state=state, pid=pid, generated=len(markers)-len(pending),
                total=len(markers), cases=cases, waiting=waiting, running=running, failure=failure,
                training={variant: read(f'{variant}/progress') for variant in ('P2b', 'P2f')},
                evaluation=read('evaluation_progress'), guidance=read('guidance_progress'))


if __name__ == '__main__':
    print('BATCH_STATUS ' + json.dumps(status(Path(sys.argv[1]).resolve())))
