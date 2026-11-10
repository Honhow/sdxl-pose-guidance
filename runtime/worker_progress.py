"""Observability only: phase log and 90-second Python stacks, no CUDA calls."""
from pathlib import Path
import atexit,faulthandler,json,os,time
_stream=None
_root=None
_started=None
def start(root):
    global _stream,_root,_started
    if _stream is not None:raise RuntimeError('Worker progress already started')
    _root=Path(root);_started=time.monotonic()
    _stream=(_root/'hybrik_worker_stacks.log').open('a',encoding='utf-8',buffering=1)
    faulthandler.enable(file=_stream,all_threads=True)
    atexit.register(close)
    phase('startup.begin')
def phase(name,**detail):
    if _stream is None:return
    record=dict(phase=name,pid=os.getpid(),elapsed_seconds=round(time.monotonic()-_started,3),**detail)
    print('WORKER '+json.dumps(record,ensure_ascii=False),flush=True)
    temporary=_root/'hybrik_worker_phase.json.tmp'
    temporary.write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    os.replace(temporary,_root/'hybrik_worker_phase.json')
    faulthandler.dump_traceback_later(90,repeat=True,file=_stream,exit=False)
def idle():
    if _stream is not None:
        phase('idle.awaiting_request')
        faulthandler.cancel_dump_traceback_later()
def close():
    global _stream
    if _stream is not None:
        faulthandler.cancel_dump_traceback_later()
        faulthandler.disable()
        _stream.close();_stream=None
