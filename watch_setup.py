"""Run a bounded local installation check. Only the REWIND services are managed."""
import ctypes, datetime as dt, json, os, subprocess, sys, time, urllib.request
from pathlib import Path
import launch

root = Path(__file__).resolve().parent
report = Path(sys.argv[1]) if len(sys.argv)>1 else root/'Setup status.md'
end = float(sys.argv[2]) if len(sys.argv)>2 else time.time()+1800
started = time.time()
history=[]
last={}
children={}
attempts={}

def record(name,value):
    if last.get(name)!=value:
        last[name]=value
        history.append(f'- {time.strftime("%H:%M:%S")}  {name} — {value}')

def publish(done=False):
    title='Monitoring ended' if done else 'Monitoring until '+time.strftime('%H:%M:%S',time.localtime(end))
    lines=['# REWIND AI setup', '',title+' · Updated '+time.strftime('%Y-%m-%d %H:%M:%S')+' local time','',
           '[Investigation workspace](http://127.0.0.1:8768/) · [Setup page](http://127.0.0.1:8767/)','',
           *[f'- **{k}** — {v}' for k,v in last.items()],'','## Changes','',*history[-60:],'',
           'The monitor stops at its deadline. Existing downloads and local servers can continue. No cloud account or billing changes.']
    tmp=report.with_suffix('.tmp')
    tmp.write_text('\n'.join(lines),encoding='utf8')
    tmp.replace(report)

def cmd(*args):
    p=subprocess.run(args,capture_output=True,text=True,timeout=15,creationflags=subprocess.CREATE_NO_WINDOW)
    return p.stdout.strip() if p.returncode==0 else ''

def docker(*args):
    return cmd('docker',*args)

def active():
    # Return only the type of REWIND download. Do not persist command lines.
    script="""Get-CimInstance Win32_Process -Filter "Name='docker.exe'" | ForEach-Object {
      if ($_.CommandLine -match 'pull.*images.hindsight.ai/hindsight') {'memory'}
      if ($_.CommandLine -match 'run.*rewind-ollama|pull.*ollama/ollama|rewind-ollama.*pull.*qwen2.5') {'model'}
    }; 'checked'"""
    return cmd('powershell.exe','-NoProfile','-Command',script).splitlines()

def recover(name,args):
    now=time.time()
    if name in children and children[name].poll() is None:return
    count,when=attempts.get(name,(0,0))
    if count>=3 or now-when<180 or now>=end:return
    attempts[name]=(count+1,now)
    with (root/'download-recovery.log').open('ab') as log:
        children[name]=subprocess.Popen(['docker',*args],stdout=log,stderr=log,stdin=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
    record('Recovery '+name,'Started retry '+str(count+1))

def api(port,path,case,timeout=8):
    req=urllib.request.Request(f'http://127.0.0.1:{port}/'+path,json.dumps(case).encode(),{'Content-Type':'application/json','X-Rewind':'1'})
    with urllib.request.urlopen(req,timeout=timeout) as r:return json.load(r)

case=dict(service='Checkout',fault='Leak',minute=23,rate=2)
def check():
    for port in (8765,8767,8768):
        if not launch.running(port):launch.ensure(port)
    state=api(8768,'replay',case)
    totals=[state['runs'][x]['total'] for x in ('baseline','expand','repair')]
    record('Replay','Passed for Checkout' if totals==[127140,35040,6000] else 'Unexpected totals')
    record('Selected memory',state['mode'])
    if not docker('info','--format','{{.ServerVersion}}'):
        record('Docker','Waiting for Docker Desktop')
        return
    record('Docker','Running')
    processes=active()
    images=docker('image','ls','--format','{{.Repository}}:{{.Tag}}').splitlines()
    hs='images.hindsight.ai/hindsight:latest'
    oll='ollama/ollama:latest'
    for image,label,proc in [(hs,'Hindsight image','memory'),(oll,'Ollama image','model')]:
        record(label,'Installed' if image in images else ('Pull process present' if proc in processes else 'Waiting'))
    safe='checked' in processes and time.time()-started>60
    if safe and hs not in images and 'memory' not in processes:
        recover('Hindsight',['pull','-q',hs])
    container=docker('inspect','-f','{{.State.Status}}','rewind-ollama')
    if safe and 'model' not in processes and not container and docker('network','inspect','-f','{{.Name}}','rewind-private'):
        recover('Ollama',['run','-d','--name','rewind-ollama','--network','rewind-private','--gpus','all','-e','OLLAMA_NUM_PARALLEL=1','-e','OLLAMA_CONTEXT_LENGTH=8192','-v','rewind-models:/root/.ollama',oll])
    if container in ('created','exited') and safe:
        recover('Start',['start','rewind-ollama'])
    models=docker('exec','rewind-ollama','ollama','list') if container=='running' else ''
    ready='qwen2.5:3b' in models
    record('Qwen 2.5 3B','Installed' if ready else ('Waiting for Ollama' if not models else 'Pending'))
    if safe and models and not ready and 'model' not in processes:
        recover('Qwen',['exec','rewind-ollama','ollama','pull','qwen2.5:3b'])
    local=state['mode']=='Local Hindsight'
    record('Hindsight retain and recall','Setup test passed' if local else 'Pending')
    if local and last.get('Cross-service check')!='Passed':
        api(8768,'memory/retain',case,60)
        rows=api(8768,'memory/recall',dict(case,service='Billing'),60)
        record('Cross-service check','Passed' if any('checkout' in x.lower() and '127140' in x.replace(',','') for x in rows) else 'Awaiting matching Checkout evidence')
    if ready and end-time.time()>200 and last.get('AI review')!='Passed' and 'review' not in attempts:
        attempts['review']=(1,time.time())
        record('AI review','Running synthetic test')
        publish()
        r=api(8768,'investigate',case,180)
        record('AI review','Passed' if r.get('model') and all(r['brief'].get(k) for k in ['hypothesis','review','plan']) else 'Incomplete')
    elif 'AI review' not in last:record('AI review','Pending')
    record('Monitor','Checks running')

try:
    # Permit display sleep. Do not change power plans or override an explicit sleep.
    ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)
    while time.time()<end:
        try:check()
        except Exception as exc:
            if last.get('AI review')=='Running synthetic test':record('AI review','Test did not finish successfully')
            record('Monitor','Check interrupted ('+type(exc).__name__+'). Retrying.')
        publish()
        time.sleep(max(0,min(40,end-time.time())))
finally:
    ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)
    record('Monitor','Finished')
    publish(True)
