"""Opt-in Windows executable integration checks. No browser windows are opened."""
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from urllib.request import build_opener, ProxyHandler, Request

ROOT = Path(__file__).resolve().parents[1]
EXE = ROOT / 'tengerLoom.exe'
OPENER = build_opener(ProxyHandler({}))
PORT = json.loads((ROOT / 'config.json').read_text())['port']


def listening(port):
    with socket.socket() as sock:
        sock.settimeout(.3)
        return sock.connect_ex(('127.0.0.1', port)) == 0


def wait_ready(url):
    for _ in range(60):
        try:
            with OPENER.open(url, timeout=1) as response:
                return json.load(response)
        except Exception:
            time.sleep(.25)
    raise AssertionError('Server did not become ready: ' + url)


def stop(process):
    if process is not None and process.poll() is None:
        subprocess.run(['taskkill.exe','/PID',str(process.pid),'/T','/F'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=False)
        process.wait(timeout=10)


def main():
    assert os.name == 'nt', 'Windows only'
    assert not listening(PORT) and not listening(11434), 'Stop this project’s servers before running this opt-in integration check.'
    with tempfile.TemporaryDirectory(prefix='Local Chat Launcher Test ') as temp:
        directory = Path(temp)
        report = directory / 'report with spaces.json'
        env = dict(os.environ, LOCAL_LLM_DATA=str(directory/'data'), OLLAMA_NO_CLOUD='1', OLLAMA_HOST='127.0.0.1:11434')
        completed = subprocess.run([str(EXE),'--self-test',str(report)],env=env,timeout=150)
        result=json.loads(report.read_text())
        assert completed.returncode == 0, result
        assert result['ready'] and result['started_application'] and result['started_backend'], result
        assert not listening(PORT) and not listening(11434), 'Owned services were not stopped'
        print('PASS: EXE starts both services and cleans up its process trees',flush=True)

        backend = application = None
        try:
            ollama = Path(os.environ['LOCALAPPDATA'])/'Programs'/'Ollama'/'ollama.exe'
            backend=subprocess.Popen([str(ollama),'serve'],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            wait_ready('http://127.0.0.1:11434/api/tags')
            application=subprocess.Popen([sys.executable,str(ROOT/'app.py')],cwd=ROOT,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            wait_ready(f'http://127.0.0.1:{PORT}/api/session')
            completed=subprocess.run([str(EXE),'--self-test',str(report)],env=env,timeout=30)
            result=json.loads(report.read_text())
            assert completed.returncode == 0 and result['ready'],result
            assert not result['started_application'] and not result['started_backend'],result
            assert application.poll() is None and backend.poll() is None,'Borrowed services were stopped'
            assert listening(PORT) and listening(11434)
            print('PASS: EXE reuses existing services and leaves them running',flush=True)
        finally:
            stop(application)
            stop(backend)

        isolated = directory/'missing application'
        isolated.mkdir()
        copy=isolated/EXE.name
        shutil.copyfile(EXE,copy)
        completed=subprocess.run([str(copy),'--self-test',str(report)],env=env,timeout=30)
        result=json.loads(report.read_text())
        assert completed.returncode == 1 and 'next to app.py' in result['error'],result
        assert not listening(PORT) and not listening(11434)
        print('PASS: Moving EXE away from project gives a clear error without starting services',flush=True)


if __name__ == '__main__':
    main()
