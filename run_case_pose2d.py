"""Run the historical fixed T4a recipe with a verified Pose2D checkpoint."""

import argparse
from pathlib import Path
import sys

import run_case

T4A = 'T4a_fixed_every5'
GEN_ALLOCATOR_LIMIT = 25_000_000_000


def configure_head_variant(variant, checkpoint):
    label = f'T4a_{variant}'
    run_case.T4_GROUPS[label] = run_case.T4_GROUPS[T4A]
    prepare = run_case.prepare_package

    def prepare_with_head(case, oracle):
        package = prepare(case, oracle)
        # The generation helpers must resolve relative assets against the copied case package.
        sys.path.insert(0, str(package))
        try:
            import model
            from common import digest, write_json
            from readout_pose2d import verify_checkpoint
        finally:
            sys.path.pop(0)
        official_load = model.load_head

        def load_pose2d(official, pipe, **options):
            verify_checkpoint(checkpoint, official, pipe.unet, variant)
            head, hooks, spec = official_load(checkpoint, pipe, **options)
            spec['head_origin'] = f'{variant} trained on SDXL Inpainting and EFT'
            write_json(package.parent / 'pose2d_head.json', dict(
                spec, variant=variant, official_sha256=digest(official)))
            return head, hooks, spec

        model.load_head = load_pose2d
        return package

    run_case.prepare_package = prepare_with_head
    return label


def cap_generation():
    sys.path.insert(0, str(run_case.PROJECT / 'runtime'))
    try:
        import select_gpu
    finally:
        sys.path.pop(0)
    original = select_gpu.allocation_plan

    def capped(free, total, **options):
        budget = original(free, total, **options)
        limit = min(budget['pytorch_allocator_limit_bytes'], GEN_ALLOCATOR_LIMIT)
        budget.update(pytorch_allocator_limit_bytes=limit, fraction=limit / total)
        return budget

    select_gpu.allocation_plan = capped


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('variant', choices=('P2b', 'P2f'))
    parser.add_argument('checkpoint', type=Path)
    parser.add_argument('--config', required=True, type=Path)
    parser.add_argument('--case', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--pose-python', required=True, type=Path)
    parser.add_argument('--baseline', required=True, type=Path)
    parser.add_argument('--t4a', required=True, type=Path)
    args = parser.parse_args()

    label = configure_head_variant(args.variant, args.checkpoint.resolve(strict=True))
    cap_generation()
    sys.argv[1:] = list(map(str, (
        '--t4-study', '--t4-groups', label, '--t4-teacher-source', 'input',
        '--config', args.config, '--case-dir', args.case, '--output', args.output,
        '--pose-python', args.pose_python, '--baseline-case', args.baseline,
        '--fixed-target-dir', args.t4a, '--visible-pose-file', args.t4a / 'visible_pose_hybrik.json',
        '--noise-fields', args.case / 'inputs/noise_fields.npz',
        '--reference-conditioning', args.case / 'frozen_conditioning.npz',
    )))
    try:
        run_case.main()
    except Exception as error:
        if run_case.ROOT is not None:
            import traceback
            run_case.dump(run_case.ROOT / 'failure.json', dict(error=str(error), traceback=traceback.format_exc()))
        raise


if __name__ == '__main__':
    main()
