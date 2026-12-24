"""Optional MIT artwork. No network access or arbitrary file sharing."""
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent
ROOT = BASE / "data" / "portrait-packs" / "arena"
DIGESTS = json.loads((BASE/"portrait-pack.json").read_text("utf8"))


def read(name):
    if name not in DIGESTS:
        return None
    path = ROOT/name
    try:
        if path.is_symlink() or path.stat().st_size > 6_000_000:
            return None
        data = path.read_bytes()
    except OSError:
        return None
    if sha256(data).hexdigest() != DIGESTS[name]:
        return None
    return data


@lru_cache(maxsize=2)
def _verified(signatures):
    return all(read(name) is not None for name,_,_ in signatures)


def available():
    try:
        signatures = []
        for name in DIGESTS:
            stat = (ROOT/name).stat()
            signatures.append((name,stat.st_mtime_ns,stat.st_size))
        return _verified(tuple(signatures))
    except OSError:
        return False
