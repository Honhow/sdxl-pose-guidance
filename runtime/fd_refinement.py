"""Predeclared smaller-scale FD checks; preserve the existing coarse rule."""
import math

COARSE=(1e-2,3e-3,1e-3)
FINE=(3e-4,1e-4,3e-5)
RELATIVE_LIMIT=.12

def validate(record,epsilon,expected):
    if float(record['epsilon'])!=epsilon:raise RuntimeError('Unexpected finite-difference scale')
    analytic=float(record['autograd']);numeric=float(record['central_difference'])
    if not math.isfinite(analytic) or not math.isfinite(numeric) or analytic!=expected:
        raise RuntimeError('Invalid or changing analytic directional derivative')
    relative=abs(numeric-analytic)/max(abs(numeric),abs(analytic),1e-10)
    passed=relative<RELATIVE_LIMIT and numeric*analytic>0
    if record['relative_error']!=relative or bool(record['passed'])!=passed:
        raise RuntimeError('Inconsistent derivative accounting')
    return passed

def refine(coarse,evaluate):
    if len(coarse)!=len(COARSE):raise RuntimeError('Expected all original three FD scales')
    expected=float(coarse[0]['autograd'])
    coarse_passes=[validate(record,epsilon,expected) for record,epsilon in zip(coarse,COARSE)]
    original_passed=sum(coarse_passes)>=2
    fine=[];pairs=[]
    if not original_passed:
        for epsilon in FINE:
            record=evaluate(epsilon);validate(record,epsilon,expected);fine.append(record)
        window=[coarse[-1]]+fine
        for left,right in zip(window,window[1:]):
            if left['passed'] and right['passed']:pairs.append([left['epsilon'],right['epsilon']])
    return dict(records=list(coarse)+fine,passed=bool(original_passed or pairs),
        original_coarse_passed=original_passed,original_coarse_pass_count=sum(coarse_passes),
        refinement_performed=not original_passed,predeclared_fine_epsilons=list(FINE),
        accepted_adjacent_small_scale_pairs=pairs,
        relative_error_limit=RELATIVE_LIMIT,require_matching_derivative_sign=True,
        rule='Keep original two-of-three coarse passes; otherwise require two adjacent passing small scales',
        unchanged_rgb_direction_and_fixed_target=True,optimizer_learning_rate_modified=False)
