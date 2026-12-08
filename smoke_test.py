"""Real HTTP/inference smoke test against a running local application.

Creates one nonprivate readiness conversation in the real chat database.
"""
import json
from urllib.request import Request, build_opener, ProxyHandler

BASE = 'http://127.0.0.1:8765'
opener = build_opener(ProxyHandler({}))

def request(path, token=None, body=None):
    headers = {'Content-Type':'application/json'}
    if token:
        headers['X-Local-Token'] = token
    data = None if body is None else json.dumps(body).encode()
    with opener.open(Request(BASE + '/api/' + path, headers=headers, data=data),timeout=600) as response:
        return json.load(response)

token = request('session')['token']
state = request('state', token)
result = request('chat', token, {'content':'Reply with exactly the single word READY.', 'rag':False, 'model':state['config']['model']})
assert result['answer'].strip() == 'READY', result['answer']
stored = request('messages/' + result['chat'], token)
assert len(stored) == 2 and stored[-1]['content'] == result['answer'], stored
print(json.dumps({'passed':True,'chat':result['chat'],'seconds':result['seconds'],'tokens_per_second':result['tokens_per_second'],'model_digest':result['model_digest']},indent=2))
