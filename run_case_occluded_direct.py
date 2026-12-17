"""Replay the historical D0 and T4a paths with the shared black-input teacher."""

import argparse
from contextlib import contextmanager
import os
from pathlib import Path
import sys
import traceback

import run_case
from run_case_d0_pose2d import LEGACY_D0, case_arguments
from run_case_kp25d_oracle import CASES
from run_case_pose2d import T4A as LEGACY_T4A, cap_generation
from common import digest, read_json, write_json
from occluded_teacher import DIRECT, DIRECT_ROTATIONS, T4A, load_teacher
from readout_nocontext import checkpoint_path
from seq_depth_1to1 import rgb_readout


def output_folder(root, case):
    return root / 'outputs' / f'stage{CASES.index(case) + 2}' / case.replace('/', '_')


def t4a_folder(root, case):
    return root / 'outputs' / f'stage{CASES.index(case) + 4}' / case.replace('/', '_')


def legacy_arguments(args, label):
    if label == DIRECT:
        run_case.ROBUST_HYBRIK_GROUPS[label] = dict(run_case.ROBUST_HYBRIK_GROUPS[LEGACY_D0])
        return case_arguments(args, label)
    if label != T4A:
        raise ValueError(f'Unsupported legacy replay: {label}')
    run_case.T4_GROUPS[label] = run_case.T4_GROUPS[LEGACY_T4A]
    return list(map(str, (
        '--t4-study', '--t4-groups', label, '--t4-teacher-source', 'input',
        '--config', args.config, '--case-dir', args.case, '--output', args.output,
        '--pose-python', args.pose_python, '--baseline-case', args.baseline,
        '--fixed-target-dir', args.teacher, '--visible-pose-file', args.teacher / 'visible_pose_hybrik.json',
        '--noise-fields', args.case / 'inputs/noise_fields.npz',
        '--reference-conditioning', args.case / 'frozen_conditioning.npz',
    )))


def s25bf_controller_config(root, checkpoint):
    learned = None

    def configure(controller):
        nonlocal learned
        from readout_nocontext import load_head

        if learned is None:
            host = read_json(root / 'host.json')
            official = Path(host['paths']['spatial_head'])
            learned = load_head(checkpoint, 'S25bF', controller.pipe, controller.hooks, official,
                                read_json(root / 'depth_config.json'))
        controller.head = rgb_readout(learned, 'S25bF')

    return configure


@contextmanager
def case_package_runtime():
    prepare = run_case.prepare_package
    source = run_case.PROJECT / 'runtime'

    def prepare_case(case, oracle):
        package = prepare(case, oracle)
        # Teacher/checkpoint preflight imports runtime helpers before the case exists.
        # Restore the legacy import boundary when run_case switches to its copy.
        for name, module in tuple(sys.modules.items()):
            path = getattr(module, '__file__', None)
            if path and Path(path).parent == source and name not in ('select_gpu', 'resource_guard'):
                del sys.modules[name]
        return package

    run_case.prepare_package = prepare_case
    try:
        yield
    finally:
        run_case.prepare_package = prepare


def generate(root, case, gpu, pose_python, label=DIRECT):
    import time
    from resource_guard import is_memory_error
    from select_gpu import GPU_RETRY_EXIT

    inputs = root / 'cases' / case
    directory = root / 'teachers' / case
    fixed, _, _ = load_teacher(directory, inputs / 'inputs')
    if label == DIRECT:
        output = output_folder(root, case)
        checkpoint = checkpoint_path(root, 'S25bF')
        configure = s25bf_controller_config(root, checkpoint)
        identity = dict(head_sha256=digest(checkpoint), teacher=fixed,
                        tracking_indices=list(DIRECT_ROTATIONS), parent_recipe=LEGACY_D0)
    else:
        output = t4a_folder(root, case)
        official = Path(read_json(root / 'host.json')['paths']['spatial_head'])
        configure = None
        identity = dict(head_sha256=digest(official), teacher=fixed, parent_recipe=LEGACY_T4A)
    stamp = output / 'occluded_teacher.json'
    if stamp.is_file():
        if read_json(stamp) != identity or not (output / 'complete.json').is_file():
            raise ValueError(f'Completed D0 trajectory differs from this protocol: {output}')
        return
    if output.exists():
        preserved = root / 'retry_history' / f'{output.name}_{label}_{time.time_ns()}'
        preserved.parent.mkdir(exist_ok=True)
        output.rename(preserved)
    config = root / f'{label}_{case.replace("/", "_")}.json'
    write_json(config, dict(main_gpu=gpu, worker_gpu=gpu, frozen_text_conditions='text_conditions.npz', hybrik={}))
    args = argparse.Namespace(config=config, case=inputs, output=output, pose_python=pose_python,
                              baseline=root / 'direct_baseline' / case.replace('/', '_'), teacher=directory)
    cap_generation()
    sys.argv[1:] = legacy_arguments(args, label)
    try:
        with case_package_runtime():
            run_case.main(configure_controller=configure)
    except Exception as error:
        if output.is_dir():
            write_json(output / 'failure.json', dict(error=str(error), traceback=traceback.format_exc()))
        if is_memory_error(error):
            raise SystemExit(GPU_RETRY_EXIT) from error
        raise
    path = output / 'protocol.json'
    protocol = read_json(path)
    if label == DIRECT and protocol['robust_hybrik_study']['direct_rotation_indices'] != list(DIRECT_ROTATIONS):
        raise ValueError('Historical D0 rotation set changed')
    protocol['occluded_teacher'] = identity
    write_json(path, protocol)
    write_json(stamp, identity)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('case', choices=CASES)
    parser.add_argument('gpu', type=int)
    parser.add_argument('pose_python', type=Path)
    parser.add_argument('--group', choices=(DIRECT, T4A), default=DIRECT)
    args = parser.parse_args()
    # run_case resolves the frozen text conditions relative to the batch cwd.
    directory = args.root.resolve()
    os.chdir(directory)
    generate(directory, args.case, args.gpu, args.pose_python, args.group)
