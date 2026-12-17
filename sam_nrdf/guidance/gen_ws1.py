"""gen100 on one shared RTX 4090: our process is capped at 20 GB. usage: gen_ws1.py case..."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import torch
import generate as g
g.c.oracle.ALLOCATOR_LIMIT = 20_000_000_000
g.SEEDS, g.LABELS, g.CASES = (100,), ('N2', 'C'), [x for n in sys.argv[1:] for x in (n, None)]      # main(0) takes CASES[0::2]
# The image decode of the NRDF step needs the memory of the UNet: park it in RAM, bring it back for the next UNet call.
PIPE = []
decode = g.c.differentiable_rgb
def parked_decode(pipe, *a):
    if torch.is_grad_enabled():
        PIPE[:] = [pipe]
        UNET.update(id(m) for m in pipe.unet.modules())
        pipe.unet.to('cpu')
        torch.cuda.empty_cache()
    return decode(pipe, *a)
def back():
    if PIPE:
        torch.cuda.empty_cache()
        PIPE.pop().unet.to('cuda')
def parts(m, x):     # also covers the checkpoint recomputation inside the backward pass
    if PIPE and id(m) in UNET:
        back()
UNET = set()
torch.nn.modules.module.register_module_forward_pre_hook(parts)
g.c.differentiable_rgb, g.r.swap.y1.evaluator
def parked_decode(pipe, *a):
    if torch.is_grad_enabled():
        PIPE[:] = [pipe]
        UNET.update(id(m) for m in pipe.unet.modules())
        pipe.unet.to('cpu')
        torch.cuda.empty_cache()
    return decode(pipe, *a)
def back():
    if PIPE:
        torch.cuda.empty_cache()
        PIPE.pop().unet.to('cuda')
def live_evaluator(pipe, *a, **k):
    f = evaluator(pipe, *a, **k)
    def call(*x, **y):
        back()
        return f(*x, **y)
    return call
g.c.differentiable_rgb = parked_decode
real = g.r.load
def load(*a):
    v = real(*a)
    torch.cuda.set_per_process_memory_fraction(20e9/torch.cuda.get_device_properties(0).total_memory)
    return v
g.r.load = load
torch.cuda.set_per_process_memory_fraction(20e9/torch.cuda.get_device_properties(0).total_memory)
if __name__ == '__main__':
    g.main(0)
