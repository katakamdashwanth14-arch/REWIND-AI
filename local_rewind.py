import os, sys, threading, time, subprocess, html, json, urllib.request
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent/'vendor'))
os.environ.pop("HINDSIGHT_API_KEY",None)
os.environ['HINDSIGHT_BASE_URL']='http://127.0.0.1:18888'
import uvicorn, app
from fastapi.responses import HTMLResponse

status='Checking Docker'
ready=False
def docker(*args):
    result=subprocess.run(['docker',*args],capture_output=True,text=True,timeout=45)
    return result.stdout.strip() if not result.returncode else ''

def restore():
    """Resume interrupted downloads on a fresh start of the setup server."""
    global status
    while not docker('info','--format','{{.ServerVersion}}'):
        status='Waiting for Docker Desktop'
        time.sleep(15)
    def run(*args):
        subprocess.run(['docker',*args],check=True)
    if not docker('network','inspect','-f','{{.Name}}','rewind-private'):
        run('network','create','rewind-private')
    image='images.hindsight.ai/hindsight:latest'
    if not docker('image','ls','-q',image):
        status='Downloading Hindsight'
        run('pull','-q',image)
    if not docker('inspect','-f','{{.State.Status}}','rewind-ollama'):
        status='Setting up Ollama'
        run('run','-d','--name','rewind-ollama','--network','rewind-private','--gpus','all',
            '-e','OLLAMA_NUM_PARALLEL=1','-e','OLLAMA_CONTEXT_LENGTH=8192',
            '-v','rewind-models:/root/.ollama','ollama/ollama:latest')
    elif docker('inspect','-f','{{.State.Running}}','rewind-ollama')!='true':
        run('start','rewind-ollama')
    for _ in range(45):
        models=docker('exec','rewind-ollama','ollama','list')
        if models:
            break
        time.sleep(2)
    if 'qwen2.5:3b' not in models:
        status='Downloading Qwen 2.5 3B'
        run('exec','rewind-ollama','ollama','pull','qwen2.5:3b')

def setup():
    global status,ready
    while True:
        try:
            restore()
            break
        except (OSError,subprocess.SubprocessError):
            status='Docker setup interrupted. Retrying in 60 seconds. Check launch-8767.log.'
            time.sleep(60)
    image='images.hindsight.ai/hindsight:latest'
    while True:
        try:
            pending=[]
            if not docker('image','ls','-q',image):
                pending.append('Hindsight image')
            if not docker('image','ls','-q','ollama/ollama:latest'):
                pending.append('Ollama image')
            elif not docker('inspect','-f','{{.State.Running}}','rewind-ollama')=='true':
                status='Starting Ollama'
                docker('start','rewind-ollama')
                time.sleep(10)
                continue
            elif 'qwen2.5:3b' not in docker('exec','rewind-ollama','ollama','list'):
                pending.append('Qwen 2.5 3B model')
            if pending:
                status='Waiting for '+', '.join(pending)
                time.sleep(15)
                continue
            status='Starting Hindsight'
            if not docker('inspect','-f','{{.State.Status}}','rewind-hindsight'):
                if not docker('run','-d','--name','rewind-hindsight','--network','rewind-private',
                    '-p','127.0.0.1:18888:8888','-p','127.0.0.1:19999:9999',
                    '-v','rewind-hindsight-data:/home/hindsight/.pg0',
                    '-e','HINDSIGHT_API_LLM_PROVIDER=ollama',
                    '-e','HINDSIGHT_API_LLM_BASE_URL=http://rewind-ollama:11434/v1',
                    '-e','HINDSIGHT_API_LLM_MODEL=qwen2.5:3b',
                    '-e','HINDSIGHT_API_LLM_MAX_CONCURRENT=1',image):
                    status='Docker failed to create rewind-hindsight. Check Docker Desktop.'
                    return
            else:
                docker('start','rewind-hindsight')
            break
        except (OSError,subprocess.TimeoutExpired):
            status='Waiting for Docker Desktop'
            time.sleep(15)
    for _ in range(120):
        try:
            with urllib.request.urlopen(app.base+'/health',timeout=5) as r:
                if r.status==200:
                    break
        except OSError:
            pass
        time.sleep(5)
    else:
        status='Hindsight health check timed out. Check rewind-hindsight logs.'
        return
    try:
        status='Testing local retain with a synthetic Checkout incident'
        def post(path,data):
            req=urllib.request.Request(app.base+'/v1/default/banks/rewind-lab/memories'+path,json.dumps(data).encode(),{'Content-Type':'application/json'})
            with urllib.request.urlopen(req,timeout=360) as res:
                return json.load(res)
        post('',{'items':[{'content':'In a synthetic Checkout incident, repairing a connection leak restored database pool capacity.','document_id':'rewind-setup-check'}]})
        status='Checking whether recall finds the saved incident'
        for _ in range(6):
            rows=post('/recall',{'query':'Checkout database pool connection leak'})['results']
            if any('checkout' in x['text'].lower() or 'leak' in x['text'].lower() for x in rows):
                app.mode='Local Hindsight'
                ready=True
                return
            time.sleep(10)
        status='Recall did not find the test incident. Check model output.'
    except Exception as e:
        status='Local memory test failed: '+str(e)[:140]

@app.app.middleware('http')
async def wait_for_setup(request,call_next):
    if not ready:
        return HTMLResponse('<meta charset=utf-8><meta http-equiv=refresh content=15><title>REWIND AI</title><body style="background:#101923;color:#eff6ff;font:18px Segoe UI;margin:12%"><b style="color:#66ebca">REWIND AI / LOCAL SETUP</b><h2>'+html.escape(status)+'</h2><p>This page refreshes every 15 seconds. Keep Docker Desktop running.</p><a style="color:#66ebca" href="http://127.0.0.1:8765/">Use offline replay</a>',headers={'Cache-Control':'no-store'})
    return await call_next(request)

if __name__=='__main__':
    threading.Thread(target=setup,daemon=True).start()
    uvicorn.run(app.app,host='127.0.0.1',port=8767,access_log=False)
