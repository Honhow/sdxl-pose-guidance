"""Full-dose sequential and simultaneous RGB/depth recipes."""

from dataclasses import dataclass
import math

from seq_depth import RGB, batch_config as prior_config


@dataclass(frozen=True)
class Recipe:
    rgb_head: str = 'official'
    target: str = 'fixed'
    update: str = 'sequential'
    project: bool = True

    def protocol(self):
        return dict(rgb_head=self.rgb_head, target=self.target, update=self.update, project=self.project,
                    schedule='every_rgb_step', dose=1., nominal_total=math.fsum(map(RGB.step_size, RGB.steps)),
                    depth_multipliers={str(step): 1. for step in RGB.steps})


RECIPES = dict(
    E1=Recipe(),
    E1x=Recipe(project=False),
    E1p=Recipe(update='simultaneous'),
    E2=Recipe(target='moving'),
    E2p=Recipe(target='moving', update='simultaneous'),
    F1=Recipe('S25bF'),
    F1p=Recipe('S25bF', update='simultaneous'),
    F2=Recipe('S25bF', target='moving'),
    F2p=Recipe('S25bF', target='moving', update='simultaneous'),
)


def batch_config():
    from readout_nocontext import RECIPES as NOCONTEXT_RECIPES

    return dict(prior_config(), rgb={'official': RGB.protocol(), 'S25bF': NOCONTEXT_RECIPES['S25bF_rgb'].protocol()},
                recipes={key: recipe.protocol() for key, recipe in RECIPES.items()},
                projection_rgb_gradient_state='pre_rgb_update')


def rgb_readout(head, name):
    if name == 'official':
        return head
    if name != 'S25bF':
        raise ValueError(f'Unexpected RGB head: {name}')

    def readout(features, embedding):
        return head(features, embedding)[:, :3]

    return readout
