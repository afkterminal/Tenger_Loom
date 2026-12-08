import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import try_hermes


class HermesTrialTests(unittest.TestCase):
    def run_trial(self, free_bytes, check_only=False, remote=False):
        calls=[]
        def backend(path,payload=None):
            calls.append((path,payload))
            if path=='/api/tags':
                return {'models':[{'name':try_hermes.MODEL,'digest':'test-digest','size':8*1024**3,'details':{'quantization_level':'Q4_K_M'}}]}
            if path=='/api/show':
                return {'remote_host':'https://example.invalid'} if remote else {}
            raise AssertionError('Inference must not be requested by a failed preflight')

        with tempfile.TemporaryDirectory() as directory:
            report=Path(directory)/'report.json'
            args=['try_hermes.py','--output',str(report)] + (['--check-only'] if check_only else [])
            with patch.object(sys,'argv',args), patch.object(try_hermes,'ollama',side_effect=backend), patch.object(try_hermes,'available_memory',return_value=free_bytes), patch.object(try_hermes,'App') as app, contextlib.redirect_stdout(io.StringIO()):
                try:
                    try_hermes.main()
                    exit_code=0
                except SystemExit as exc:
                    exit_code=exc.code
                app.assert_not_called()
            return exit_code,json.loads(report.read_text()),calls

    def test_insufficient_ram_never_loads_model(self):
        exit_code,report,calls=self.run_trial(4*1024**3)
        self.assertEqual(1,exit_code)
        self.assertEqual('not_run_insufficient_memory',report['status'])
        self.assertFalse(report['memory_preflight_passed'])
        self.assertFalse(any(path=='/api/chat' for path,_ in calls))

    def test_check_only_never_loads_model_even_with_enough_ram(self):
        exit_code,report,calls=self.run_trial(12*1024**3,check_only=True)
        self.assertEqual(0,exit_code)
        self.assertEqual('metadata_checked',report['status'])
        self.assertTrue(report['memory_preflight_passed'])
        self.assertFalse(any(path=='/api/chat' for path,_ in calls))

    def test_remote_metadata_is_rejected(self):
        exit_code,report,_=self.run_trial(12*1024**3,remote=True)
        self.assertEqual(1,exit_code)
        self.assertEqual('error',report['status'])
        self.assertIn('remote metadata rejected',report['error'])


if __name__=='__main__':
    unittest.main()
