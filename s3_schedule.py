"""Map the ten S3 updates onto a shorter Euler grid."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Clock:
    n: int
    baseline: bool = False

    def __post_init__(self):
        if self.n not in (20, 40, 100):
            raise ValueError(self.n)

    @property
    def steps(self):
        return () if self.baseline else tuple(range(self.n // 20, self.n // 2 + 1, self.n // 20))

    def s100(self, step):
        if step not in self.steps:
            raise ValueError(step)
        return step * 100 // self.n

    def step_size(self, step):
        return 1. / self.s100(step)

    def table(self, grid, reference):
        if len(grid) != self.n or len(reference) != 100:
            raise ValueError('Euler grid length')
        return [dict(step=i, s100=self.s100(i), lr=self.step_size(i), timestep=float(grid[i-1]),
                     timestep100=float(reference[self.s100(i)-1])) for i in self.steps]


GROUPS = {f'B0_{n}': (Clock(n, True), False) for n in (20, 40)}
for n in (20, 40):
    for suffix in ('', '_D'):
        GROUPS[f'BD_S3_w025_N{n}{suffix}_oc'] = (Clock(n), bool(suffix))
