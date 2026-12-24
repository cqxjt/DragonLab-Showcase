"""Start one loopback DragonLab service. Only the backend process receives API keys."""
import getpass
import json
import os
import socket
import subprocess
import sys
import time
import warnings
from http.client import HTTPConnection, HTTPException
from pathlib import Path
from threading import Thread

ROOT = Path(__file__).resolve().parent
STOP = ROOT / 'data' / 'stop.request'
HOST, PORT = '127.0.0.1', 8731
KEYS = ('OPENAI_API_KEY', 'DEEPSEEK_API_KEY')


class LaunchError(Exception):
    """A safe message for the operator, never containing a key or response body."""


def running():
    """None = no listener, False = Alpha/offline, True = Beta with both keys."""
    conn = HTTPConnection(HOST, PORT, timeout=3)
    try:
        conn.request('GET', '/api/config')
        response = conn.getresponse()
        cfg = json.load(response)
        if response.status == 200 and cfg.get('title') == '100枚金币与一次背叛':
            return cfg.get('beta', {}).get('ready') is True
    except ConnectionRefusedError:
        return None
    except (OSError, HTTPException, ValueError, AttributeError):
        pass
    finally:
        conn.close()
    raise LaunchError(f'无法确认 {PORT} 端口上的服务是龙巢。请检查端口后重试。')


def read_keys():
    values = {}
    for name in KEYS:
        value = os.environ.get(name, '').strip()
        if not value:
            if not sys.stdin or not sys.stdin.isatty():
                raise LaunchError(f'缺少 {name}。请双击「启动双模型.cmd」在本机输入。')
            # Never fall back to an input() prompt that echoes a credential.
            with warnings.catch_warnings():
                warnings.simplefilter('error', getpass.GetPassWarning)
                try:
                    value = getpass.getpass(f'{name}（输入不显示，回车确认）: ').strip()
                except getpass.GetPassWarning:
                    raise LaunchError('无法隐藏输入。请从本机控制台启动。') from None
        if not value or not value.isascii() or not value.isprintable() or ' ' in value:
            raise LaunchError(f'{name} 为空或格式不正确，未切换服务。')
        values[name] = value
    if values[KEYS[0]] == values[KEYS[1]]:
        raise LaunchError('两家服务商需要各自的密钥，未切换服务。')
    return values


def open_browser(live):
    suffix = {'access': '?panel=access', 'home': ''}.get(live, '#live' if live else '')
    url = f'http://{HOST}:{PORT}/' + suffix
    # Windows ShellExecute may pass the calling process environment to the
    # default browser. Use a separate, sanitized process without changing the
    # server's own environment while requests are being handled.
    clean = {k: v for k, v in os.environ.items() if k.upper() not in KEYS}
    if live == 'home' and _open_window(url, clean):
        return
    subprocess.run([sys.executable, '-I', '-S', '-m', 'webbrowser', url],
                   env=clean, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL)


def open_private(port=PORT):
    """Retry in a private window without deleting cookies or passing an OAuth URL to a process."""
    url = f'http://{HOST}:{int(port)}/?panel=access&private=1'
    clean = {k: v for k, v in os.environ.items() if k.upper() not in KEYS}
    return _open_window(url, clean, private=True)


def _open_window(url, clean, *, private=False):
    """Keep the currently playing arena visible instead of replacing its active tab."""
    for relative, flag in (('Google/Chrome/Application/chrome.exe', '--incognito'),
                           ('Microsoft/Edge/Application/msedge.exe', '--inprivate')):
        for folder in ('ProgramFiles', 'ProgramFiles(x86)'):
            prefix = os.environ.get(folder)
            if not prefix or not Path(prefix).is_absolute():
                continue
            path = Path(prefix) / relative
            if path.is_file():
                try:
                    args = [str(path)] + ([flag] if private else []) + ['--new-window', url]
                    subprocess.Popen(args, env=clean,
                                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL, cwd=path.parent)
                    return True
                except OSError:
                    continue
    return False


def request_stop():
    """Wait for our own launcher to acknowledge shutdown, not just close TCP."""
    STOP.parent.mkdir(exist_ok=True)
    STOP.touch()
    for _ in range(80):
        time.sleep(.1)
        if not STOP.exists() and running() is None:
            return
    STOP.unlink(missing_ok=True)
    raise LaunchError('本目录的服务未确认停止。请检查原启动窗口，稍后重试。')


def serve(show, live):
    import uvicorn
    # Secure the port before Uvicorn runs startup callbacks against SQLite.
    with socket.socket() as listener:
        try:
            listener.bind((HOST, PORT))
        except OSError:
            raise LaunchError(f'无法监听 {PORT} 端口，请确认原服务已停止。') from None

        STOP.parent.mkdir(exist_ok=True)
        STOP.unlink(missing_ok=True)
        server = uvicorn.Server(uvicorn.Config('app:app', host=HOST, port=PORT, access_log=False))

        def watch():
            while not server.started:
                time.sleep(.1)
            if show:
                Thread(target=open_browser, args=(live,), daemon=True).start()
            while not server.should_exit:
                if STOP.exists():
                    server.should_exit = True
                    break
                time.sleep(.5)

        Thread(target=watch, daemon=True).start()
        try:
            server.run(sockets=[listener])
        finally:
            STOP.unlink(missing_ok=True)


def main():
    args = set(sys.argv[1:])
    if args - {'--no-browser', '--live', '--connect', 'stop'}:
        raise LaunchError('启动参数有误。请勿通过命令行参数传递密钥。')
    state = running()
    if 'stop' in args:
        if state is not None:
            request_stop()
        return
    live = '--live' in args
    show = '--no-browser' not in args
    if live and state is not True:
        print('在本机输入的密钥仅用于本次运行。启动后，在网页上选择试跑才会调用模型。')
        values = read_keys()
        # The operator could have started another window during the prompts.
        state = running()
        if state is False:
            print('正在安全重启本目录的龙巢服务，已保存的比赛将保留。')
            request_stop()
            state = None
        if state is None:
            os.environ.update(values)
    page = 'access' if '--connect' in args else live
    if state is None:
        serve(show, page)
    elif show:
        open_browser(page)


if __name__ == '__main__':
    os.chdir(ROOT)
    try:
        main()
    except LaunchError as error:
        sys.exit(str(error))
    except (EOFError, KeyboardInterrupt):
        pass
