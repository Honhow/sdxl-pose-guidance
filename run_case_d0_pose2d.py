"""Replay the historical D0 recipe with the official or a verified Pose2D head."""

import argparse
from pathlib import Path
import sys
import traceback

import run_case
from run_case_pose2d import cap_generation

LEGACY_D0 = 'D0_t4a_direct'
VARIANTS = ('off', 'P2b', 'P2f')


def register_variant(variant):
    if variant not in VARIANTS:
        raise ValueError(f'Unknown D0 head: {variant}')
    label = f'D0_{variant}'
    run_case.ROBUST_HYBRIK_GROUPS[label] = dict(run_case.ROBUST_HYBRIK_GROUPS[LEGACY_D0])
    return label


def case_arguments(args, label):
    return list(map(str, (
        '--robust-hybrik-study', '--robust-hybrik-groups', label,
        '--config', args.config, '--case-dir', args.case, '--output', args.output,
        '--pose-python', args.pose_python, '--baseline-case', args.baseline,
        '--fixed-target-dir', args.teacher, '--visible-pose-file', args.teacher / 'visible_pose_hybrik.json',
        '--noise-fields', args.case / 'inputs/noise_fields.npz',
        '--reference-conditioning', args.case / 'frozen_conditioning.npz',
    )))


def install_head(variant, checkpoint):
    prepare = run_case.prepare_package

    def prepare_with_head(case, oracle):
        package = prepare(case, oracle)
        sys.path.insert(0, str(package))
        try:
            import model
            from common import digest, write_json
            from readout_pose2d import verify_checkpoint
        finally:
            sys.path.pop(0)
        original_load = model.load_head

        def load_selected(official, pipe, **options):
            selected = official
            if checkpoint is not None:
                verify_checkpoint(checkpoint, official, pipe.unet, variant)
                selected = checkpoint
            head, hooks, spec = original_load(selected, pipe, **options)
            if checkpoint is not None:
                spec['head_origin'] = f'{variant} trained on SDXL Inpainting and EFT'
            write_json(package.parent / 'pose2d_head.json',
                       dict(spec, variant=variant, official_sha256=digest(official)))
            return head, hooks, spec

        model.load_head = load_selected
        return package

    run_case.prepare_package = prepare_with_head


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('variant', choices=VARIANTS)
    parser.add_argument('--checkpoint', type=Path)
    for name in ('config', 'case', 'output', 'pose-python', 'baseline', 'teacher'):
        parser.add_argument(f'--{name}', required=True, type=Path)
    args = parser.parse_args()
    if (args.checkpoint is None) != (args.variant == 'off'):
        parser.error('Supply --checkpoint for P2b or P2f. The off variant uses the official checkpoint.')
    checkpoint = args.checkpoint.resolve(strict=True) if args.checkpoint is not None else None
    label = register_variant(args.variant)
    cap_generation()
    install_head(args.variant, checkpoint)
    sys.argv[1:] = case_arguments(args, label)
    try:
        run_case.main()
    except Exception as error:
        if run_case.ROOT is not None:
            run_case.dump(run_case.ROOT / 'failure.json', dict(error=str(error), traceback=traceback.format_exc()))
        raise


if __name__ == '__main__':
    main()
