"""Use the original S3 and masked Direct implementations on short Euler grids."""
from dataclasses import dataclass

import torch
import run_case_bd_s1_direct as bd
from s3_schedule import Clock, GROUPS


@dataclass(frozen=True)
class Trial(bd.swap.Recipe):
    clock: Clock
    direct: bool = False

    @property
    def n(self):
        return self.clock.n

    @property
    def baseline(self):
        return self.clock.baseline

    @property
    def steps_active(self):
        return self.clock.steps

    @property
    def method(self):
        return 'baseline' if self.baseline else ('spatial_direct' if self.direct else 'spatial')

    @property
    def body_maps(self):
        return not self.baseline

    def protocol(self):
        if self.baseline:
            spec = dict(substeps=[], direct=None, native_epsilon='exact every step')
        else:
            source = bd.RECIPES['BD_S3_w025_D_oc'] if self.direct else bd.swap.RECIPES['BD_S3_w025_oc']
            spec = source.protocol()
            spec['depth_multipliers'] = {str(i): 1. for i in self.steps_active}
        return dict(spec, steps=list(self.steps_active), num_inference_steps=self.n,
                    clock='none' if self.baseline else 'reciprocal_s100',
                    step_size=None if self.baseline else '1/s100')


RECIPES = {key: Trial('BD', 'S3', .25, 'oc', clock, direct) for key, (clock, direct) in GROUPS.items()}
bd.swap.euler.RECIPES.update(RECIPES)


def baseline_step(pipe, common, heads):
    extra = {key: common[key] for key in ('text_embeds', 'time_ids')}

    def apply(origin, timestep, sigma, step):
        frozen = origin.clone()
        scaled = pipe.scheduler.scale_model_input(torch.cat((origin, origin)), timestep)
        sample = torch.cat((scaled, common['mask'], common['masked_image_latent']), dim=1)
        u, c = pipe.unet(sample, timestep, encoder_hidden_states=common['context'],
                         added_cond_kwargs=extra, return_dict=False)[0].chunk(2)
        native = (u + 7.5 * (c - u)).float()
        heads[1].clear()
        eps, pose = bd.y1.evaluator(pipe, common, heads, timestep, False)(origin)
        torch.testing.assert_close(eps, native, rtol=0, atol=0)
        torch.testing.assert_close(origin, frozen, rtol=0, atol=0)
        return origin, dict(native_exact=True, depth_active=False, mask_active=False), native, pose

    return apply


if __name__ == '__main__':
    bd.main(RECIPES)
