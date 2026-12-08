"""Memory-checked Hermes 4 trial. Requires a running local Ollama server.

The trial never changes config.json or reads personal chats/memory. It requests
model unloading after generation. The memory estimate is not a fit guarantee.
"""
import argparse
import ctypes
import json
import os
from pathlib import Path
import tempfile
from app import App, ollama

MODEL = 'hf.co/bartowski/NousResearch_Hermes-4-14B-GGUF:Q4_K_M'


def available_memory():
    if os.name != 'nt':
        raise RuntimeError('This memory preflight currently supports Windows only.')

    class MemoryStatus(ctypes.Structure):
        _fields_ = [('length',ctypes.c_uint32),('load',ctypes.c_uint32)] + [
            (name,ctypes.c_uint64) for name in (
                'total_physical','available_physical','total_pagefile','available_pagefile',
                'total_virtual','available_virtual','available_extended_virtual')]

    status = MemoryStatus()
    status.length = ctypes.sizeof(status)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        raise OSError('Could not read available physical memory.')
    return status.available_physical


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',default='eval-results-hermes4-trial.json')
    parser.add_argument('--check-only',action='store_true',help='Inspect metadata and RAM without loading weights.')
    args = parser.parse_args()
    report = {'model':MODEL,'context':4096,'max_output_tokens':128,'rag_enabled':False}
    try:
        models = ollama('/api/tags').get('models',[])
        installed = next((model for model in models if model['name']==MODEL),None)
        if not installed:
            raise RuntimeError('Download Hermes first: powershell -File scripts/Pull-Model.ps1 -Model "' + MODEL + '"')
        info = ollama('/api/show',{'model':MODEL})
        if installed.get('remote_host') or info.get('remote_host') or info.get('remote_model'):
            raise RuntimeError('Expected local model weights; remote metadata rejected.')
        free = available_memory()
        # Weight size plus an estimate for the 4K KV cache, buffers, and headroom.
        required = installed['size'] + int(1.5 * 1024**3)
        report.update(model_digest=installed['digest'],quantization=installed.get('details',{}).get('quantization_level'),
                      weight_bytes=installed['size'],available_memory_bytes=free,estimated_memory_needed_bytes=required)
        thinking_values = info.get('thinking', {}).get('values', [])
        think = False if not thinking_values or False in thinking_values else None
        report['think'] = think
        if args.check_only:
            report.update(status='metadata_checked',memory_preflight_passed=free>=required)
        elif free < required:
            report.update(status='not_run_insufficient_memory',memory_preflight_passed=False)
            print('Hermes is installed, but the trial was not run. Available: %.2f GiB; estimated need: %.2f GiB.' % (free/1024**3,required/1024**3))
            print('Close unused memory-heavy apps, then rerun. The current chatbot default is unchanged.')
        else:
            def backend(path,payload=None):
                if path == '/api/chat':
                    payload = dict(payload,keep_alive=0)
                return ollama(path,payload)

            with tempfile.TemporaryDirectory(prefix='tengerloom-hermes-trial-') as directory:
                app = App(directory,backend)
                app.config.update(num_ctx=4096,num_predict=128,temperature=0.2,think=think,num_gpu=0)
                app.config['model_thinking'] = {MODEL:think}
                result = app.chat({'model':MODEL,'content':'Reply with exactly the single word READY.','rag':False})
                report.update(status='inference_completed',memory_preflight_passed=True,result=result)
                print('Hermes answer:',result['answer'])
                print('End-to-end seconds:',result['seconds'],'Decode tokens/second:',result['tokens_per_second'])
    except Exception as exc:
        report.update(status='error',error=str(exc))
        print('Trial error:',exc)
    finally:
        Path(args.output).write_text(json.dumps(report,indent=2),encoding='utf-8')
        print('Report:',args.output)
    if report.get('status') in ('error','not_run_insufficient_memory'):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
