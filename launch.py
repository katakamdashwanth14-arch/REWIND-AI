"""Reuse running REWIND servers, or launch missing ones on Windows."""
from pathlib import Path
import os, socket, subprocess, sys, time, urllib.request, webbrowser

ROOT=Path(__file__).resolve().parent
SERVICES={8765:['-m','uvicorn','app:app','--host','127.0.0.1','--port','8765'],
          8767:['local_rewind.py'],8768:['investigator.py']}

def url(port):
    return f'http://127.0.0.1:{port}/'

def running(port):
    try:
        with socket.create_connection(('127.0.0.1',port),timeout=1):
            pass
    except OSError:
        return False
    with urllib.request.urlopen(url(port),timeout=5) as response:
        if b'REWIND AI' not in response.read(2048):
            raise RuntimeError(f'Port {port} is occupied by another app.')
    return True

def ensure(port):
    if running(port):
        print('Already running',url(port))
        return
    env=dict(os.environ,PYTHONPATH=str(ROOT/'vendor'))
    for name in ['HINDSIGHT_API_KEY','HINDSIGHT_BASE_URL']:
        env.pop(name,None)
    log=ROOT/f'launch-{port}.log'
    with log.open('ab') as out:
        child=subprocess.Popen([sys.executable,*SERVICES[port]],cwd=ROOT,env=env,
            stdin=subprocess.DEVNULL,stdout=out,stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NO_WINDOW)
    for _ in range(80):
        if child.poll() is not None:
            break
        if running(port):
            print('Started',url(port))
            return
        time.sleep(.25)
    raise RuntimeError(f'Startup failed. Check {log}')

if __name__=='__main__':
    check='--check' in sys.argv
    if check:
        for port in SERVICES:
            print(url(port),running(port))
    else:
        if not (ROOT/'vendor'/'uvicorn').exists():
            subprocess.check_call([sys.executable,'-m','pip','install','--target',str(ROOT/'vendor'),'-r',str(ROOT/'requirements.txt')])
        for port in SERVICES:
            ensure(port)
        if '--no-browser' not in sys.argv:
            webbrowser.open(url(8768))
