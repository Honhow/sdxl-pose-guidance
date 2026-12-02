"""Detect lost GPU headroom before a full backward; never signal other jobs."""
def check():
    import torch
    free,total=torch.cuda.mem_get_info(0)
    allocated=torch.cuda.memory_allocated(0);reserved=torch.cuda.memory_reserved(0)
    available_for_this_process=free+reserved
    from select_gpu import memory_config
    minimum=memory_config()['resource_guard_min']
    if available_for_this_process<minimum*1024**3:
        raise RuntimeError('RESOURCE_RETRY_CUDA_OOM: GPU headroom changed; free plus own reserved %.2fGiB, own allocated %.2fGiB; need%gGiB total available to this process; no other job stopped'%
                           (available_for_this_process/1024**3,allocated/1024**3,minimum))

def is_memory_error(exc):
    message = str(exc).lower()
    return any(marker in message for marker in (
        'cuda out of memory',
        'cuda error: out of memory',
        'resource_retry_cuda_oom',
        'outofmemoryerror',
    ))
