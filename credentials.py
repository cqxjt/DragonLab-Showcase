"""DragonLab credentials never pass through an HTTP request from the UI.

API keys entered in the native window default to memory-only. The optional
persistent store uses the signed-in Windows user's DPAPI outside the project.
Only one DragonLab process owns a store. Tests use a separate temporary store.
"""
import copy
import json
import os
import secrets
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

KEYS = {"openai": "OPENAI_API_KEY", "deepseek": "DEEPSEEK_API_KEY"}
NAMES = {"openai": "OpenAI", "deepseek": "DeepSeek"}
ROOT = Path(__file__).resolve().parent
KEY_WINDOW = ROOT / "key_window.py"
PROMPT = threading.Lock()


class AccessError(Exception):
    """Only messages written by DragonLab; never network, OS or validation text."""


def location():
    if "DRAGONLAB_DB" in os.environ:
        return Path(os.environ["DRAGONLAB_DB"]).resolve().with_suffix(".test.dpapi")
    return Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData" / "Local"))) / "DragonLab" / "access.v1.dpapi"


def protect(data):
    import win32crypt
    return win32crypt.CryptProtectData(data, "DragonLab", None, None, None, 1)


def unprotect(blob, entropy=None):
    import win32crypt
    return win32crypt.CryptUnprotectData(blob, entropy, None, None, 1)[1]


def _write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = protect(json.dumps(data, ensure_ascii=False).encode("utf-8"))
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix="access-", suffix=".dpapi",
                                     delete=False) as f:
        temp = Path(f.name)
        try:
            f.write(payload)
            f.flush()
            os.fsync(f.fileno())
        except Exception:
            f.close()
            temp.unlink(missing_ok=True)
            raise
    try:
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


class Vault:
    def __init__(self, path=None):
        self.path = path or location()
        self.lock = threading.RLock()
        self.session = {}
        self.failed = False
        self.data = dict(version=1, keys={}, accounts={}, selected=None, host=None, welcomed=False)
        try:
            if self.path.exists():
                saved = json.loads(unprotect(self.path.read_bytes()))
                if saved["version"] != 1 or not isinstance(saved["accounts"], dict) or not isinstance(saved["keys"], dict):
                    raise ValueError
                self.data.update(saved)
        except Exception:
            # Never replace an unreadable store or fall back to a plaintext file.
            self.failed = True

    def read(self):
        with self.lock:
            return copy.deepcopy(self.data)

    def change(self, operation):
        with self.lock:
            if self.failed:
                raise AccessError("无法解锁本机凭据，请使用原 Windows 用户启动。原文件已保留。")
            data = self.read()
            result = operation(data)
            try:
                _write(self.path, data)
            except Exception:
                raise AccessError("Windows 凭据保护或保存失败，未保存明文。") from None
            self.data = data
            return result

    def token(self, provider):
        with self.lock:
            if provider in self.session:
                return self.session[provider]
            return self.data["keys"].get(provider) or os.getenv(KEYS[provider], "").strip()

    def source(self, provider):
        with self.lock:
            if not self.token(provider):
                return ""
            if provider in self.session:
                return "session"
            return "windows" if provider in self.data["keys"] else "environment"

    def put_key(self, provider, value, remember=False):
        with self.lock:
            if value:
                if not (value.isascii() and value.isprintable() and " " not in value
                        and value.startswith("sk-") and 16 <= len(value) <= 1024):
                    raise AccessError("密钥格式不正确，请核对对应平台的 API Key。")
                if provider == "deepseek" and value.startswith(("sk-proj-", "sk-svcacct-", "sk-admin-")):
                    raise AccessError("这看起来是 OpenAI 密钥，请核对服务商。")
                if provider == "openai" and value.startswith("sk-admin-"):
                    raise AccessError("请使用模型调用密钥，不要使用管理密钥。")
                if any(self.token(other) == value for other in KEYS if other != provider):
                    raise AccessError("不能将同一密钥发给两家平台。")
            if remember and value:
                self.change(lambda d: d["keys"].update({provider: value}))
                self.session.pop(provider, None)
            else:
                if provider in self.data["keys"]:
                    self.change(lambda d: d["keys"].pop(provider))
                # Empty string masks a pre-existing environment variable for this run.
                self.session[provider] = value

    def contains_secret(self, text):
        with self.lock:
            candidates = [self.token(p) for p in KEYS] + list(self.data["keys"].values())
            for a in self.data["accounts"].values():
                candidates.extend(a.get(k) for k in ("access_token", "refresh_token", "id_token"))
            return any(v and v in text for v in candidates)


vault = Vault()


def prompt_key(provider):
    """A separate native dialog. An anonymous pipe carries only a sealed answer."""
    if not PROMPT.acquire(blocking=False):
        raise AccessError("已有输入窗口，请先完成或取消。")
    try:
        entropy = secrets.token_bytes(32)
        env = {k: v for k, v in os.environ.items() if k.upper() not in KEYS.values()}
        try:
            completed = subprocess.run(
                [sys.executable, "-I", "-X", "utf8", str(KEY_WINDOW), provider],
                input=entropy, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env,
                cwd=ROOT, timeout=300, creationflags=subprocess.CREATE_NO_WINDOW,
            )
            if completed.returncode:
                raise ValueError
            if not completed.stdout:
                return False
            reply = json.loads(unprotect(completed.stdout, entropy))
            if reply.get("provider") != provider or type(reply["remember"]) is not bool:
                raise ValueError
            value = reply["key"]
            if not isinstance(value, str) or not value:
                raise ValueError
        except subprocess.TimeoutExpired:
            raise AccessError("密钥窗口已超时，请重新打开。") from None
        except Exception:
            raise AccessError("无法使用本机密钥窗口。请检查 Windows 桌面及 Python 依赖。") from None
        vault.put_key(provider, value, reply["remember"])
        return True
    finally:
        PROMPT.release()
