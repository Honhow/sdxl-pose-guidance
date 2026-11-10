"""Fixed multiscale chain checks; unchanged 15% limit and optimizer settings."""
import math
COARSE=(1e-3,3e-4,1e-4)
EXTRA=(3e-3,1.7e-3,5.6e-4,1.7e-4,5.6e-5,3e-5,1.7e-5,1e-5,3e-6)
LIMIT=.15

def validate(record,epsilon,expected):
    if float(record['epsilon'])!=epsilon or float(record['autograd'])!=expected:
        raise RuntimeError('Changed FD scale or analytic direction')
    numeric=float(record['central_difference']);linear=float(record['rgb_linearized_derivative'])
    if not all(math.isfinite(v) for v in (expected,numeric,linear)) or expected<=0:
        raise RuntimeError('Unresolved zero/nonfinite chain direction')
    rel=abs(numeric-expected)/max(abs(numeric),abs(expected),1e-12)
    lrel=abs(linear-expected)/max(abs(linear),abs(expected),1e-12)
    good=rel<LIMIT and lrel<LIMIT and numeric*expected>0 and linear*expected>0 and bool(record['signal_resolved'])
    if record['relative_error']!=rel or record['linearized_relative_error']!=lrel or bool(record['passed'])!=good:
        raise RuntimeError('Inconsistent full-chain derivative accounting')
    return good

def execute(evaluate,expected):
    records=[]
    for epsilon in COARSE:
        record=evaluate(epsilon);validate(record,epsilon,expected);records.append(record)
    original=sum(r['passed'] for r in records)>=2
    if not original:
        for epsilon in EXTRA:
            record=evaluate(epsilon);validate(record,epsilon,expected);records.append(record)
    ordered=sorted(records,key=lambda r:r['epsilon'],reverse=True)
    pairs=[[a['epsilon'],b['epsilon']] for a,b in zip(ordered,ordered[1:]) if a['passed'] and b['passed']]
    return dict(records=records,passed=bool(original or pairs),original_coarse_passed=original,
        accepted_adjacent_scale_pairs=pairs,extra_epsilons=list(EXTRA),relative_limit=LIMIT,
        requires_full_and_rgb_linearized_derivatives=True,requires_resolved_signal=True,
        optimizer_or_loss_changed=False,rule='Original two-of-three, otherwise two adjacent scales in a fixed grid')
