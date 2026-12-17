"""Generate one occluded n/p/c batch recipe for the two frozen seeds."""

import argparse
import fcntl
from pathlib import Path

import run_case_moving_teacher_n as generation
from moving_teacher_npc import RECIPES
from moving_teacher_npc_steps import bind_step
from moving_teacher_npc_trajectory import run_trajectory
from resource_guard import is_memory_error
from select_gpu import GPU_RETRY_EXIT, InsufficientFreeMemory


if __name__ == '__main__':
    # Use the original black-input and checkpoint setup with the joint-batch step driver.
    generation.RECIPES = RECIPES
    generation.bind_step = bind_step
    generation.run_trajectory = run_trajectory
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('case', choices=generation.CASES)
    parser.add_argument('label', choices=RECIPES)
    args = parser.parse_args()
    root = args.root.resolve()
    work = generation.output_folder(root, args.case) / 'workers' / args.label
    work.mkdir(parents=True, exist_ok=True)
    try:
        with (work / 'generation.lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            generation.generate(root, args.case, args.label, work)
    except Exception as error:
        if isinstance(error, InsufficientFreeMemory) or is_memory_error(error):
            print(f'GPU memory retry: {error}', flush=True)
            raise SystemExit(GPU_RETRY_EXIT) from error
        raise
