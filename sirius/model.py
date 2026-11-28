from pathlib import Path
from threading import Lock
from urllib.request import Request,urlopen
import json,os,re,secrets,socket,subprocess,time
ROOT=Path(__file__).resolve().parent
MODEL='Qwen2.5-1.5B-Instruct · Q4_K_M'

def discover_path(override,env,rel):
    if override or os.environ.get(env):return Path(override or os.environ[env]).expanduser().resolve()
    places=[ROOT/'runtime',*(parent/'sirius-runtime' for parent in ROOT.parents),ROOT.parent.parent/'work'/'sirius-runtime']
    return next((p/rel for p in places if (p/rel).is_file()),None)

class LocalModel:
    def __init__(self,binary,weights):
        self.binary=binary;self.weights=weights;self.lock=Lock();self.token=secrets.token_hex(24);self.proc=None
    @property
    def label(self):
        if not self.weights:
            return MODEL
        stem = re.sub(r'-\d{5}-of-\d{5}$', '', self.weights.stem)
        known = {'qwen2.5-1.5b-instruct-q4_k_m': MODEL,
                 'qwen2.5-7b-instruct-q4_k_m': 'Qwen2.5-7B-Instruct · Q4_K_M',
                 'qwen3-4b-instruct-2507-q4_k_m': 'Qwen3-4B-Instruct-2507 · Q4_K_M'}
        return known.get(stem.casefold(), self.weights.name)

    @property
    def installed(self):return bool(self.binary and self.weights and self.binary.is_file() and self.weights.is_file())
    def ready(self):
        if not self.proc or self.proc.poll() is not None:
            return False
        try:
            request = Request(self.endpoint + '/health', headers={'Authorization': 'Bearer ' + self.token})
            with urlopen(request, timeout=1) as response:
                return response.status == 200
        except OSError:
            return False

    def start(self):
        if self.proc and self.proc.poll() is None:return
        if not self.installed:raise RuntimeError('Локальная LLM не установлена.')
        with socket.socket() as s:
            s.bind(('127.0.0.1',0));port=s.getsockname()[1]
        self.endpoint=f'http://127.0.0.1:{port}'
        args=[str(self.binary),'--model',str(self.weights),'--host','127.0.0.1','--port',str(port),'--api-key',self.token,'--ctx-size','6144','--parallel','1','--gpu-layers','0','--threads','4','--offline','--no-ui']
        self.proc=subprocess.Popen(args,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        until=time.monotonic()+65
        while time.monotonic()<until and self.proc.poll() is None:
            if self.ready():
                return
            time.sleep(.25)
        self.stop();raise RuntimeError('llama.cpp не запустился.')
    def ask(self,system,data,schema):
        with self.lock:
            self.start()
            payload={'messages':[{'role':'system','content':system},{'role':'user','content':json.dumps(data,ensure_ascii=False)}],
                'temperature':0,'seed':71,'max_tokens':250,'response_format':{'type':'json_schema','json_schema':{'name':'structured','strict':True,'schema':schema}}}
            req=Request(self.endpoint+'/v1/chat/completions',data=json.dumps(payload).encode(),headers={'Content-Type':'application/json','Authorization':'Bearer '+self.token})
            with urlopen(req,timeout=75) as resp:body=json.load(resp)
            return json.loads(body['choices'][0]['message']['content'])
    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:self.proc.kill();self.proc.wait()
