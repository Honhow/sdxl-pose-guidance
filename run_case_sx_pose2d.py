"""Use the established T4a, D0 and hidden-NRDF entry paths for add1."""
import argparse
from dataclasses import dataclass
import math
from pathlib import Path
import sys
import traceback

import run_case
from run_case_d0_pose2d import LEGACY_D0, cap_generation, case_arguments, install_head
from run_case_pose2d import T4A


BASE_DOSE = math.fsum(1 / step for step in run_case.EVERY5)
MILD = (3., 3., 1., .3, .3)
STRONG = (10., 10., 3., .3, .3)


@dataclass(frozen=True)
class Recipe:
    phase: str
    head: str
    baseline: str
    interval: int = 5
    dose: str = 'native'
    direct_target: str = ''
    weights: tuple = MILD

    @property
    def steps(self):
        return tuple(range(self.interval, 51, self.interval))

    @property
    def scale(self):
        if self.dose == 'native':
            return 1.
        total = 1. if self.dose == 'unit' else BASE_DOSE
        return total / math.fsum(1 / step for step in self.steps)

    @property
    def direct_weights(self):
        return {step: self.weights[(step-1)//10] for step in self.steps} if self.direct_target else {}

    def protocol(self):
        step_sizes = {str(step): self.scale * (1 / step) for step in self.steps}
        recipe = dict(phase=self.phase, baseline=self.baseline, head=self.head,
                      guided_steps=list(self.steps), step_scale=self.scale, step_sizes=step_sizes,
                      sum_step_sizes=math.fsum(step_sizes.values()))
        if self.direct_target:
            recipe['joint_update'] = dict(
                spatial_weight=1., direct_target=self.direct_target, spatial_target=(
                    'stitched current teacher' if self.direct_target == 'hidden_r2' else 'fixed T4a'),
                teacher_rule={'current_preview': 'r0', 'hidden_r2': 'r2', 'fixed_input': 'archived D0'}[self.direct_target],
                rotation_reference='occluded child joints in archived input HybrIK uv0',
                direct_weights={str(step): weight for step, weight in self.direct_weights.items()},
                gradient_state='same pre-update latent', latent_support='inside mask',
                normalization='masked component RMS, then masked combined RMS', line_search=False)
        return recipe


RECIPES = {
    **{f'T4at1_{head}': Recipe('t4a', head, f'T4a_{head}', dose='unit')
       for head in ('off', 'P2b', 'P2f')},
    **{f'D0t1_{head}': Recipe('d0', head, f'D0_{head}', dose='unit')
       for head in ('off', 'P2b', 'P2f')},
    'SX_P2f': Recipe('sx', 'P2f', 'D0_P2f', direct_target='current_preview'),
    'SXf_P2f': Recipe('sx', 'P2f', 'SX_P2f', direct_target='fixed_input'),
    'SX10_P2f': Recipe('sx', 'P2f', 'SX_P2f', direct_target='current_preview', weights=STRONG),
    **{f'SX{suffix}_P2f': Recipe('sx', 'P2f', 'SX_P2f', interval, dose, 'current_preview')
       for suffix, interval, dose in (
           ('e2', 2, 'matched'), ('e1', 1, 'matched'), ('e2full', 2, 'native'), ('e1full', 1, 'native'),
           ('t1', 5, 'unit'), ('e2t1', 2, 'unit'), ('e1t1', 1, 'unit'))},
    'P2_P2f': Recipe('idea2', 'P2f', 'P2'),
    'S2_P2f': Recipe('idea2', 'P2f', 'S2'),
    'P2t1_P2f': Recipe('idea2', 'P2f', 'P2_P2f', dose='unit'),
    'S2t1_P2f': Recipe('idea2', 'P2f', 'S2_P2f', dose='unit'),
    'P2sx_P2f': Recipe('idea2', 'P2f', 'P2_P2f', direct_target='hidden_r2'),
    'P2sxt1_P2f': Recipe('idea2', 'P2f', 'P2t1_P2f', dose='unit', direct_target='hidden_r2'),
}
PHASES = {phase: tuple(label for label, recipe in RECIPES.items() if recipe.phase == phase)
          for phase in ('t4a', 'd0', 'sx', 'idea2')}


def register_group(label):
    recipe = RECIPES[label]
    if recipe.phase == 't4a':
        run_case.T4_GROUPS[label] = run_case.T4_GROUPS[T4A]
        return
    if recipe.phase == 'idea2':
        group = dict(run_case.HIDDEN_NRDF_GROUPS[label[:2]])
        run_case.HIDDEN_NRDF_GROUPS[label] = group
    else:
        group = dict(run_case.ROBUST_HYBRIK_GROUPS[LEGACY_D0], guided_steps=recipe.steps)
    run_case.ROBUST_HYBRIK_GROUPS[label] = group


def arguments_for(args):
    arguments = case_arguments(args, args.label)
    if RECIPES[args.label].phase == 't4a':
        arguments[:2] = ['--t4-study', '--t4-groups']
        arguments += ['--t4-teacher-source', 'input']
    return arguments


def configure(controller, recipe):
    if recipe.scale != 1.:
        controller.spatial_step_scale = recipe.scale
    if recipe.direct_target:
        controller.parallel_direct_target = recipe.direct_target
        controller.parallel_direct_weights = recipe.direct_weights


def install_protocol(recipe):
    dump = run_case.dump
    assert_guidance = run_case.assert_nrdf_guidance

    def dump_recipe(path, value):
        if Path(path).name == 'protocol.json' and any(
                key in value for key in ('t4_study', 'robust_hybrik_study', 'hidden_nrdf_study')):
            value['add1'] = recipe.protocol()
            if recipe.direct_target:
                value.update(direct_initial_eta=None, direct_line_search_trials=0)
                if recipe.phase == 'sx':
                    value['readout_target'] = 'Archived fixed T4a spatial target'
                    value['robust_hybrik_study'].update(
                        direct_rotation_indices='Archived input uv0 and occlusion mask', direct_gate=None,
                        moving_target='See add1.joint_update')
                else:
                    value['hidden_nrdf_study'].update(direct_lr=None, direct_line_scales=0)
        return dump(path, value)

    run_case.dump = dump_recipe
    if recipe.direct_target:
        def assert_parallel(method, steps, observed, *, input_teacher=False):
            assert_guidance(method, steps, observed, input_teacher=recipe.direct_target == 'fixed_input')

        run_case.assert_nrdf_guidance = assert_parallel


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('label', choices=RECIPES)
    parser.add_argument('--checkpoint', type=Path)
    for name in ('config', 'case', 'output', 'pose-python', 'baseline', 'teacher'):
        parser.add_argument(f'--{name}', required=True, type=Path)
    args = parser.parse_args()
    recipe = RECIPES[args.label]
    if (args.checkpoint is None) != (recipe.head == 'off'):
        parser.error('Supply --checkpoint for P2b or P2f. The off groups use the official head.')
    checkpoint = args.checkpoint.resolve(strict=True) if args.checkpoint is not None else None
    register_group(args.label)
    install_protocol(recipe)
    cap_generation()
    install_head(recipe.head, checkpoint)
    sys.argv[1:] = arguments_for(args)
    try:
        run_case.main(configure_controller=lambda controller: configure(controller, recipe),
                      allow_hidden_subset=recipe.phase == 'idea2')
    except Exception as error:
        if run_case.ROOT is not None:
            run_case.dump(run_case.ROOT / 'failure.json', dict(error=str(error), traceback=traceback.format_exc()))
        raise


if __name__ == '__main__':
    main()
