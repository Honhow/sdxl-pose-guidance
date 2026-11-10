"""Detect lost GPU headroom before a full backward; never signal other jobs."""
def check():
    import torch
    free,total=torch.cuda.mem_get_info(0)
    allocated=torch.cuda.memory_allocated(0);reserved=torch.cuda.memory_reserved(0)
    available_for_this_process=free+reserved
    if available_for_this_process<34*1024**3:
        raise RuntimeError('RESOURCE_RETRY_CUDA_OOM: GPU headroom changed; free plus own reserved %.2fGiB, own allocated %.2fGiB; need34GiB total available to this process; no other job stopped'%
                           (available_for_this_process/1024**3,allocated/1024**3))

def is_memory_error(exc):
    text=str(exc).lower()
    return 'cuda out of memory' in text or 'resource_retry_cuda_oom' in text or 'outofmemoryerror' in text
