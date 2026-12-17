"""Pre-Direct teacher updates and the matched fixed-teacher control."""

from dataclasses import dataclass

from moving_teacher import CONTROLS, Recipe


@dataclass(frozen=True)
class PreDirectRecipe(Recipe):
    @property
    def updates_teacher(self):
        return self.rule != 'fixed' and (self.rule != 'm0' or self.alpha != 0)

    def protocol(self):
        protocol = super().protocol()
        protocol.update(update_reading='theta_pre_direct' if self.updates_teacher else None,
                        update_phase='after Direct, before Euler' if self.updates_teacher else None,
                        preview_reads_per_guidance_step=1)
        if not self.updates_teacher:
            protocol['updated_targets'] = protocol['initial_targets'].copy()
        return protocol


RECIPES = {
    f'{base[:-3]}_{name}_oc': PreDirectRecipe(base, rule, 'b', alpha)
    for base in CONTROLS[1:]
    for name, rule, alpha in (('n0b', 'm0', .3), ('n1b', 'm1', .3), ('n2b', 'm2', .3), ('nfb', 'fixed', 0.))
}
MATCHED = {label: label.replace('_n', '_m') for label, recipe in RECIPES.items() if recipe.updates_teacher}
ARCHIVED_BATCH = 'moving_teacher_20261211_113240_ws2'
INSPECTION_STEPS = (10, 30, 50)
REUSED = (*CONTROLS, *MATCHED.values())


def display_row(base):
    labels = [label for label, recipe in RECIPES.items() if recipe.base == base]
    return tuple(group for label in labels for group in (label, MATCHED.get(label)) if group is not None)


DISPLAY = (CONTROLS, *(display_row(base) for base in CONTROLS[1:]))
