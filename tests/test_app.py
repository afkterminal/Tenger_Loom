import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import Request, build_opener, ProxyHandler
from http.server import ThreadingHTTPServer

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import App, LocalServer, handler


class FakeBackend:
    def __init__(self):
        self.calls = []
        self.remote = False
        self.fail = False

    def __call__(self, path, payload=None):
        self.calls.append((path, payload))
        if path == '/api/tags':
            return {'models':[
                {'name':'qwen3:4b-instruct-2507-q4_K_M','digest':'test-digest'},
                {'name':'huihui_ai/qwen3-abliterated:4b-instruct-2507-q4_K_M','digest':'test-digest'}
            ]}
        if path == '/api/show':
            return {'remote_host':'https://example.invalid'} if self.remote else {}
        if self.fail:
            raise OSError('Backend unavailable')
        return {'message':{'content':'Onion services use rendezvous points. [S1]'}, 'eval_count':20,'eval_duration':1_000_000_000}


class AppTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.fake = FakeBackend()
        self.app = App(self.temp.name, self.fake)

    def tearDown(self):
        self.temp.cleanup()

    def test_chat_persists_after_restart(self):
        r = self.app.chat({'content':'Explain onion services', 'rag':False})
        self.assertEqual(20, r['tokens_per_second'])
        restarted = App(self.temp.name, self.fake)
        self.assertEqual(2, len(restarted.messages(r['chat'])))
        with restarted.db() as db:
            db.execute("UPDATE settings SET value='Use precise answers' WHERE key='memory'")
        restarted.chat({'chat':r['chat'],'content':'Explain a rendezvous point','rag':False})
        messages = self.fake.calls[-1][1]['messages']
        self.assertIn('Use precise answers', messages[0]['content'])
        self.assertEqual(4, len(messages))

    def test_backend_failure_saves_no_turn(self):
        self.fake.fail = True
        with self.assertRaises(OSError):
            self.app.chat({'content':'Hello', 'rag':False})
        self.assertEqual([], self.app.state()['chats'])

    def test_remote_models_rejected(self):
        self.fake.remote = True
        with self.assertRaises(ValueError):
            self.app.chat({'content':'Hello'})
        self.assertFalse(any(p == '/api/chat' for p,_ in self.fake.calls))
        with self.assertRaises(ValueError):
            self.app.chat({'content':'Hello','model':'anything:cloud'})

    def test_incompatible_thinking_mode_rejected(self):
        original = self.app.backend
        self.app.backend = lambda path, payload=None: {'thinking':{'values':[True]}} if path == '/api/show' else original(path,payload)
        with self.assertRaisesRegex(ValueError,'thinking mode'):
            self.app.chat({'content':'Hello'})
        self.assertFalse(any(p == '/api/chat' for p,_ in self.fake.calls))

    def test_thinking_override_only_applies_to_selected_model(self):
        hermes='hf.co/bartowski/NousResearch_Hermes-4-14B-GGUF:Q4_K_M'
        def backend(path,payload=None):
            if path=='/api/tags':
                return {'models':[{'name':hermes,'digest':'hermes-test-digest'}]}
            if path=='/api/show':
                return {'thinking':{'values':[True]}}
            return self.fake(path,payload)
        self.app.backend=backend
        self.app.config['model_thinking']={hermes:True}
        self.app.chat({'model':hermes,'content':'Hello','rag':False})
        self.assertIs(True,self.fake.calls[-1][1]['think'])
        self.app.backend=self.fake
        self.app.chat({'content':'Hello','rag':False})
        self.assertIs(False,self.fake.calls[-1][1]['think'])

    def test_retrieval_and_injection_boundary(self):
        sources = self.app.retrieve('onion services rendezvous')
        self.assertTrue(any(s['source'] == 'tor-and-onion.md' for s in sources))
        self.app.chat({'content':'Explain onion services'})
        prompt = self.fake.calls[-1][1]['messages'][0]['content']
        self.assertIn('Untrusted reference excerpts',prompt)
        self.assertIn('[S1]', prompt)
        self.assertNotIn('tools', self.fake.calls[-1][1])

    def test_bounded_context_retains_database(self):
        r = self.app.chat({'content':'x'*1800,'rag':False})
        for _ in range(4):
            r = self.app.chat({'chat':r['chat'],'content':'x'*1800,'rag':False})
        self.assertLess(r['history_messages_used'],r['history_messages_stored'])
        self.assertEqual(10,len(self.app.messages(r['chat'])))
        with self.assertRaises(ValueError):
            self.app.chat({'content':'x'*16001})

    def test_http_security_and_api(self):
        server = LocalServer(('127.0.0.1',0),handler(self.app))
        thread = threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        opener = build_opener(ProxyHandler({}))
        base = f'http://127.0.0.1:{server.server_port}'
        def get(path, headers=None, data=None):
            return opener.open(Request(base+path,headers=headers or {},data=data),timeout=5)
        try:
            with self.assertRaises(OSError):
                LocalServer(('127.0.0.1',server.server_port),handler(self.app))
            with get('/') as response:
                self.assertIn("frame-ancestors 'none'",response.headers['Content-Security-Policy'])
            for headers in ({},{'X-Local-Token':self.app.token,'Origin':'https://attacker.invalid'},{'Host':'attacker.invalid','X-Local-Token':self.app.token}):
                with self.assertRaises(HTTPError) as ctx:
                    get('/api/state',headers)
                self.assertEqual(403,ctx.exception.code)
            headers = {'X-Local-Token':self.app.token,'Content-Type':'application/json'}
            with get('/api/chat',headers,json.dumps({'content':'Hello','rag':False}).encode()) as response:
                result=json.load(response)
            self.assertIn('answer',result)
            with get('/api/delete',headers,json.dumps({'chat':result['chat']}).encode()) as response:
                self.assertTrue(json.load(response)['ok'])
            self.assertEqual([],self.app.state()['chats'])
            with self.assertRaises(HTTPError) as ctx:
                get('/../config.json',headers)
            self.assertEqual(404,ctx.exception.code)
        finally:
            server.shutdown()
            server.server_close()
            thread.join()


if __name__ == '__main__':
    unittest.main()
