"""Local credential handling and launcher handoff. Never contact a paid provider."""
import getpass
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import Mock, patch

import launch


DEMO_KEYS = dict(OPENAI_API_KEY='sk-proj-' + 'fixture-a'*3, DEEPSEEK_API_KEY='sk-' + 'fixture-b'*3)


class LaunchTests(unittest.TestCase):
    def test_clean_private_retry(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'Google/Chrome/Application/chrome.exe'
            path.parent.mkdir(parents=True)
            path.touch()
            with patch.dict(os.environ,DEMO_KEYS | {'ProgramFiles':d}), patch.object(subprocess,'Popen') as run:
                self.assertTrue(launch.open_private(18736))
            argv=run.call_args.args[0]
            self.assertEqual(argv,[str(path),'--incognito','--new-window',
                                   'http://127.0.0.1:18736/?panel=access&private=1'])
            self.assertFalse(set(DEMO_KEYS) & set(run.call_args.kwargs["env"]))
            self.assertFalse(any(value in str(argv) for value in DEMO_KEYS.values()))

    def setUp(self):
        self.enterContext(patch.dict(os.environ, {key: '' for key in launch.KEYS}))
        self.enterContext(patch.object(sys, 'argv', ['launch.py', '--live']))
        self.enterContext(patch('builtins.print'))

    def test_missing_key_only_and_restart(self):
        os.environ['OPENAI_API_KEY'] = DEMO_KEYS['OPENAI_API_KEY']
        with patch.object(sys, 'stdin', Mock(isatty=lambda: True)), \
             patch.object(getpass, 'getpass', return_value=DEMO_KEYS['DEEPSEEK_API_KEY']) as prompt, \
             patch.object(launch, 'running', return_value=False), \
             patch.object(launch, 'request_stop') as stop, patch.object(launch, 'serve') as serve:
            launch.main()
            prompt.assert_called_once()
            self.assertIn('DEEPSEEK_API_KEY', prompt.call_args.args[0])
            stop.assert_called_once()
            serve.assert_called_once_with(True, True)
            self.assertTrue(all(os.environ[k] == v for k, v in DEMO_KEYS.items()))

    def test_blank_or_unsafe_prompt_never_interrupts_running_service(self):
        with patch.object(sys, 'stdin', Mock(isatty=lambda: True)), \
             patch.object(launch, 'running', return_value=False), \
             patch.object(launch, 'request_stop') as stop, patch.object(launch, 'serve') as serve:
            for bad in ['', 'invalid\tvalue', getpass.GetPassWarning('unsafe')]:
                with patch.object(getpass, 'getpass', side_effect=[DEMO_KEYS['OPENAI_API_KEY'],bad]):
                    with self.assertRaises(launch.LaunchError):
                        launch.main()
                    self.assertFalse(os.environ['OPENAI_API_KEY'])
            stop.assert_not_called()
            serve.assert_not_called()

    def test_server_ready_and_browser_process_is_sanitized(self):
        os.environ.update(DEMO_KEYS)
        with patch.object(launch, 'running', return_value=True), \
             patch.object(launch, 'request_stop') as stop, patch.object(getpass, 'getpass') as prompt, \
             patch.object(subprocess, 'run') as run:
            for argv, suffix in [(['launch.py','--live'], '/#live'), (['launch.py'], '/')]:
                with patch.object(sys, 'argv', argv):
                    launch.main()
                self.assertTrue(run.call_args.args[0][-1].endswith(suffix))
                self.assertTrue(set(launch.KEYS).isdisjoint(run.call_args.kwargs['env']))
                for value in DEMO_KEYS.values():
                    self.assertNotIn(value, repr(run.call_args.args))
            self.assertEqual(run.call_count, 2)
            stop.assert_not_called()
            prompt.assert_not_called()

    def test_unrecognized_listener_cannot_be_stopped(self):
        response = Mock(status=200, read=lambda: b'{"title":"Unrelated"}')
        with patch.object(launch, 'HTTPConnection') as conn, patch.object(launch, 'request_stop') as stop:
            conn.return_value.getresponse.return_value = response
            with self.assertRaises(launch.LaunchError):
                launch.main()
            stop.assert_not_called()


class LauncherHandoff(unittest.TestCase):
    def test_isolated_offline_live_stop(self):
        # Two launcher processes share a temporary directory and a spare loopback port.
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            with socket.socket() as sock:
                sock.bind(('127.0.0.1',0))
                port = sock.getsockname()[1]
            self.assertNotIn(port, (8731,18731))
            shutil.copyfile(launch.__file__,folder / 'launch.py')
            shutil.copyfile(launch.privacy.__file__,folder / 'privacy.py')
            (folder / 'start.py').write_text(f'import launch\nlaunch.PORT={port}\nlaunch.main()\n', encoding='utf8')
            (folder / 'app.py').write_text("""
import os
from fastapi import FastAPI
app=FastAPI()
@app.get('/api/config')
def config():
    return {'title':'100枚金币与一次背叛', 'beta':{'ready':all(os.environ.get(k) for k in ('OPENAI_API_KEY','DEEPSEEK_API_KEY'))}}
""",encoding='utf8')
            env = {k:v for k,v in os.environ.items() if k.upper() not in launch.KEYS}
            command = [sys.executable,'-X','utf8','start.py','--no-browser']
            servers=[]
            log = folder / 'launcher.log'
            with patch.object(launch,'PORT',port), log.open('wb') as stream:
                try:
                    for live in [False,True]:
                        servers.append(subprocess.Popen(command+(['--live'] if live else []),
                            cwd=tmp, env=env | (DEMO_KEYS if live else {}), stdin=subprocess.DEVNULL,
                            stdout=stream, stderr=subprocess.STDOUT))
                        deadline=time.monotonic()+20
                        while time.monotonic()<deadline and servers[-1].poll() is None:
                            if launch.running() is live:
                                break
                            time.sleep(.15)
                        self.assertIs(launch.running(),live)
                        if live:
                            self.assertEqual(servers[0].wait(timeout=5),0)
                    subprocess.run(command+['stop'], cwd=tmp,env=env,check=True,timeout=15,
                                   stdout=stream,stderr=subprocess.STDOUT)
                    self.assertEqual(servers[-1].wait(timeout=5),0)
                    self.assertIsNone(launch.running())
                    self.assertFalse((folder/'data'/'stop.request').exists())
                finally:
                    for process in servers:
                        if process.poll() is None:
                            process.terminate()
                            process.wait(timeout=5)
            for value in DEMO_KEYS.values():
                self.assertNotIn(value.encode(),log.read_bytes())


if __name__=='__main__':
    unittest.main()
