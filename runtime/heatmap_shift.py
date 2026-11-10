"""Snapshot overlapping heatmap shifts in memory; installed files are untouched."""
from types import FunctionType
from functools import update_wrapper
import hashlib,inspect,textwrap

def fixed_function(fn):
    source=textwrap.dedent(inspect.getsource(fn));changed=source
    for statement in ('heatmaps[:, :, 1:] = heatmaps[:, :, 0:-1]',
                      'heatmaps[:, :, :, 1:] = heatmaps[:, :, :, 0:-1]',
                      'heatmaps[:, :, :, :, 1:] = heatmaps[:, :, :, :, 0:-1]'):
        if changed.count(statement+'\n')!=1:raise RuntimeError('Unexpected native heatmap shift source')
        changed=changed.replace(statement+'\n',statement+'.clone()\n',1)
    if fn.__closure__:raise RuntimeError('Unexpected heatmap closure')
    namespace=dict(fn.__globals__);exec(compile(changed,'<snapshot-heatmap-shift>','exec'),namespace)
    new=FunctionType(namespace[fn.__name__].__code__,fn.__globals__,fn.__name__,fn.__defaults__)
    new.__kwdefaults__=fn.__kwdefaults__;update_wrapper(new,fn)
    if inspect.signature(new)!=inspect.signature(fn):raise RuntimeError('Heatmap signature changed')
    metadata=dict(rhs_snapshot_assignments=3,installed_source_files_edited=False,
        original_function_sha256=hashlib.sha256(source.encode()).hexdigest(),
        snapshot_function_sha256=hashlib.sha256(changed.encode()).hexdigest())
    new._snapshot_shift_metadata=metadata
    return new,metadata

def install(model):
    kind=type(model);old=kind.flip_heatmap
    if hasattr(old,'_snapshot_shift_metadata'):return old._snapshot_shift_metadata
    new,metadata=fixed_function(old);kind.flip_heatmap=new
    return metadata
