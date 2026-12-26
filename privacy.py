"""Privacy rules shared by the native dialog, launcher and API adapters.

No credentials are loaded here. In particular the standalone launcher must
not open the Windows vault just to start the browser.
"""
import os
import re
import unicodedata

KEYS = {"openai": "OPENAI_API_KEY", "deepseek": "DEEPSEEK_API_KEY"}


def key_error(provider, value):
    if (provider not in KEYS or not isinstance(value, str)
            or not re.fullmatch(r"sk-[a-zA-Z0-9_-]{13,1021}", value)):
        return "密钥格式不正确，请核对对应平台的 API Key。"
    lower = value.lower()
    if lower.startswith("sk-admin-"):
        return "请使用模型调用密钥，不要使用管理密钥。"
    if provider == "deepseek" and lower.startswith(("sk-proj-", "sk-svcacct-", "sk-org-")):
        return "这看起来是 OpenAI 密钥，请核对服务商。"
    if provider == "openai" and lower.startswith(("sk-deepseek-", "sk-ds-")):
        return "这看起来是 DeepSeek 密钥，请核对服务商。"
    # A generic sk- prefix cannot establish which service issued the key.
    return ""


def child_environ():
    private_suffixes = ("_API_KEY", "_APIKEY", "_ACCESS_TOKEN", "_REFRESH_TOKEN",
                        "_AUTH_TOKEN", "_SECRET", "_PASSWORD", "_TOKEN")
    return {k:v for k,v in os.environ.items()
            if k.upper() not in ("API_KEY", "DSH_KEY", "GPT_KEY", "OPENAI_KEY", "DEEPSEEK_KEY")
            and not k.upper().endswith(private_suffixes)}


_PRIVATE = re.compile(
    r"(?<![a-z0-9])sk-[a-z0-9_-]{12,}|bearer\s+\S{8,}|eyJ[\w-]{8,}\.[\w-]+\.[\w-]+|"
    r"(?:github_pat_|gh[pousr]_)[a-z0-9_]{15,}|"
    r"""(?:api[_ -]?key|token|password|passwd|secret|(?:gpt|dsh)[_ -]?key|密钥|密码)["']?\s*[:=]\s*\S+|"""
    r"[\w.+%-]+@[\w.-]+\.[a-z]{2,}|(?<![a-z0-9])1[3-9](?:[ -]?\d){9}(?![a-z0-9])|"
    r"(?<!\d)\d{6}(?:19|20)\d{9}[\dx](?!\d)|"
    r"(?:微信号?|手机号?|身份证号?|家庭住址|qq号?)\s*[:=]\s*\S+|"
    r"[a-z]:[\\/]+users[\\/]|/(?:users|home)/|file://",
    re.I)


def private_text(value):
    text = unicodedata.normalize("NFKC", value)
    return bool(_PRIVATE.search("".join(c for c in text if unicodedata.category(c) != "Cf")))
