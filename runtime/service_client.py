"""Persistent two-environment transport; explicit RGB vector-Jacobian products."""
from pathlib import Path
import json,os,queue,subprocess,threading,time
import numpy as np
from common import PACKAGE,read_json,within
class Client:
    def __init__(self,root,asset,gpu):
        self.root=Path(root).resolve();self.messages=queue.Queue()
        existing=[int(p.name[4:]) for p in (self.root/'ipc').glob('job_*') if p.is_dir() and p.name[4:].isdigit()]
        self.counter=max(existing,default=0)
        env=os.environ.copy();env.update(CUDA_VISIBLE_DEVICES=str(gpu),HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',PYTHONDONTWRITEBYTECODE='1')
        self.stderr=(self.root/'hybrik_process_stderr.log').open('a',encoding='utf-8')
        self.process=subprocess.Popen([asset['python'],'-u','-B',str(PACKAGE/'hybrik_service.py'),'--root',str(self.root)],
            cwd=asset['repo'],env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=self.stderr,text=True,bufsize=1)
        def reader():
            for line in self.process.stdout:self.messages.put(line.rstrip('\n'))
            self.messages.put('@@EXIT@@')
        self.thread=threading.Thread(target=reader,daemon=True);self.thread.start()
        try:self.wait('@@READY@@')
        except Exception:
            self.stderr.close()
            raise
    def _exit_error(self):
        details=''
        startup=self.root/'hybrik_startup_failure.json'
        if startup.is_file():
            try:
                value=read_json(startup);details=value.get('error','')+'\n'+value.get('traceback','')
            except Exception:pass
        if not details:
            path=self.root/'hybrik_process_stderr.log'
            if path.is_file():details=path.read_text(encoding='utf-8',errors='replace')[-12000:]
        return RuntimeError('HybrIK service exited. Worker details:\n'+details+'\nLogs: '+str(self.root))
    def wait(self,prefix):
        started=time.monotonic();last=started
        while time.monotonic()-started<1800:
            try:line=self.messages.get(timeout=5)
            except queue.Empty:
                if self.process.poll() is not None:raise self._exit_error()
                if time.monotonic()-last>45:print('Waiting for existing HybrIK service; seconds=',round(time.monotonic()-started),flush=True);last=time.monotonic()
                continue
            if line=='@@EXIT@@':raise self._exit_error()
            if line.startswith(prefix):return line[len(prefix):]
            print('HybrIK:',line,flush=True)
        raise TimeoutError('HybrIK service did not return within30 minutes')
    def call(self,operation,image,keep=False,**arguments):
        self.counter+=1;folder=self.root/'ipc'/('job_'+str(self.counter).zfill(6));folder.mkdir(parents=True,exist_ok=False)
        if not within(folder,self.root):raise RuntimeError('IPC path escaped root')
        data=image.detach().float().cpu().numpy() if hasattr(image,'detach') else np.asarray(image)
        if data.shape==(1,3,1024,1024):data=data[0]
        np.save(folder/'rgb.npy',data.astype(np.float32),allow_pickle=False)
        req=dict(folder=str(folder),operation=operation,**arguments)
        self.process.stdin.write(json.dumps(req)+'\n');self.process.stdin.flush()
        result=json.loads(self.wait('@@RESULT@@'))
        if not result['ok']:raise RuntimeError(result['error']+'; see '+str(folder/'worker_failure.json'))
        with np.load(folder/'response.npz',allow_pickle=False) as z:arrays={k:z[k].copy() for k in z.files}
        info=read_json(folder/'response.json');info['ipc_folder']=str(folder)
        if not keep:
            (folder/'rgb.npy').unlink()
            if operation in ('track','estimate'):(folder/'response.npz').unlink()
        return arrays,info,folder/'response.npz'
    def close(self):
        if self.process.poll() is None:
            try:
                self.process.stdin.write('{"operation":"stop"}\n');self.process.stdin.flush();self.process.stdin.close()
            except BrokenPipeError:pass
            try:self.process.wait(timeout=60)
            except subprocess.TimeoutExpired:
                # Popen owns/reaps this exact child; no external PID is discovered or signalled.
                print('Closing unresponsive own HybrIK child; PID',self.process.pid,flush=True)
                self.process.terminate()
                try:self.process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    self.process.kill();self.process.wait(timeout=10)
        self.stderr.close()
