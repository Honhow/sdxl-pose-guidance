"""Value-preserving in-memory adapter using each original function's globals.

A SMPL method named hybrik calls a distinct module-global hybrik function.
Compiling the method into its own execution namespace must not shadow that
module-global reference with the method itself.
"""
from contextlib import contextmanager
from functools import update_wrapper
from types import FunctionType
import inspect,textwrap

def replacement(fn):
    src=textwrap.dedent(inspect.getsource(fn));count=src.count('.detach()')
    if not count:return fn,0
    if fn.__closure__ or fn.__code__.co_freevars:
        raise RuntimeError('Gradient adapter is limited to the reviewed closure-free HybrIK functions')
    changed=src.replace('.detach()','.clone()')
    namespace=dict(fn.__globals__)
    exec(compile(changed,'<value-preserving-hybrik-gradient-adapter>','exec'),namespace)
    compiled=namespace[fn.__name__]
    if compiled.__code__.co_freevars:
        raise RuntimeError('Unexpected free variables in gradient adapter')
    # Bind the new code to the ORIGINAL module namespace. In particular,
    # SMPL_layer.hybrik must still resolve the imported LBS hybrik function.
    new=FunctionType(compiled.__code__,fn.__globals__,fn.__name__,fn.__defaults__)
    new.__kwdefaults__=None if fn.__kwdefaults__ is None else dict(fn.__kwdefaults__)
    update_wrapper(new,fn)
    if new.__globals__ is not fn.__globals__ or inspect.signature(new)!=inspect.signature(fn):
        raise RuntimeError('Original global namespace or call signature changed')
    return new,count

@contextmanager
def adapted(model,enabled):
    if not enabled:yield {};return
    import importlib
    lbs=importlib.import_module('hybrik.models.layers.smpl.lbs');kind=type(model.smpl)
    entries=[(lbs,'batch_inverse_kinematics_transform'),(lbs,'batch_inverse_kinematics_transform_naive'),(kind,'forward'),(kind,'hybrik')]
    originals=[];changes={}
    try:
        for obj,name in entries:
            old=getattr(obj,name);new,n=replacement(old);originals.append((obj,name,old));setattr(obj,name,new);changes[str(obj)+'.'+name]=n
        if not any(changes.values()):raise RuntimeError('Expected reviewed native stop-gradient sites')
        yield changes
    finally:
        for obj,name,old in originals:setattr(obj,name,old)
