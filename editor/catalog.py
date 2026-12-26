"""The installed catalog is an allow-list. Browser input never becomes a path."""
import hashlib
import json
from collections import OrderedDict
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from threading import BoundedSemaphore, Lock

from fastapi import HTTPException

MAX_BYTES = 16 * 1024 * 1024
MAX_PIXELS = 20_000_000
ROLES = ("脸部", "服装", "画风", "动作", "整体")
PREFIXES = ("static/characters/", "data/portrait-packs/", "data/material-candidates/")
_previews = OrderedDict()
_preview_lock = Lock()
decode_slots = BoundedSemaphore(2)


@lru_cache(maxsize=1)
def _catalog():
    entries = json.loads(Path(__file__).with_name("catalog.json").read_text("utf-8"))
    assert len(entries) == len({i["id"] for i in entries}) == len({i["digest"] for i in entries})
    return entries


def inventory(root: Path) -> list[dict]:
    """Never discover files by scanning the disk, including optional art packs."""
    return [dict(item) for item in _catalog()]


def source(root, item):
    path = item.get("path", "")
    if not path.startswith(PREFIXES) or "\\" in path or ":" in path:
        raise ValueError
    candidate = root
    for part in path.split("/"):
        if not part or part in (".", ".."):
            raise ValueError
        candidate /= part
        if candidate.is_symlink() or candidate.is_junction():
            raise ValueError
    if not candidate.is_file() or not candidate.resolve().is_relative_to(root.resolve()):
        raise ValueError
    return candidate


def verify(data, item):
    if (len(data) != item["bytes"] or len(data) > MAX_BYTES or
            hashlib.sha256(data).hexdigest() != item["digest"]):
        raise ValueError
    return data


def original(root, item):
    try:
        with source(root, item).open("rb") as file:
            return verify(file.read(MAX_BYTES + 1), item)
    except (OSError, ValueError):
        raise HTTPException(409, f'「{item["title"]}」原图缺失或内容已变。请添加指纹相同的原图后重试。') from None


@lru_cache(maxsize=256)
def _matches(path, size, digest, modified, created):
    with path.open("rb") as file:
        return verify(file.read(MAX_BYTES + 1), {"bytes": size, "digest": digest}) is not None


def available(root, item):
    try:
        path = source(root, item)
        stat = path.stat()
        return stat.st_size == item["bytes"] and _matches(
            path, item["bytes"], item["digest"], stat.st_mtime_ns, stat.st_ctime_ns)
    except (OSError, ValueError):
        return False


def inspect_image(data):
    from PIL import Image
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "单张图片最大 16 MB。")
    try:
        with Image.open(BytesIO(data), formats=("PNG", "JPEG", "WEBP")) as im:
            if im.width * im.height > MAX_PIXELS or max(im.size) > 8192:
                raise HTTPException(413, "图片上限为 2000 万像素，最长边 8192。")
            if getattr(im, "is_animated", False):
                raise ValueError
            im.verify()
        with Image.open(BytesIO(data), formats=("PNG", "JPEG", "WEBP")) as im:
            im.load()
            return dict(w=im.width, h=im.height, mime=Image.MIME[im.format],
                        bytes=len(data), digest=hashlib.sha256(data).hexdigest())
    except (OSError, ValueError, SyntaxError, EOFError, Image.DecompressionBombError):
        raise HTTPException(422, "请选择一张完整的静态 PNG、JPEG 或 WebP 图片。") from None


def share_png(data):
    """Render a derivative. Never send the stored bytes as an error fallback."""
    from PIL import Image, ImageOps
    try:
        with decode_slots, Image.open(BytesIO(data), formats=("PNG", "JPEG", "WEBP")) as image:
            if (image.width * image.height > MAX_PIXELS or max(image.size) > 8192
                    or getattr(image, "is_animated", False)):
                raise ValueError
            ImageOps.exif_transpose(image, in_place=True)
            mode = "RGBA" if image.has_transparency_data else "RGB"
            with image.convert(mode) as pixels:
                pixels.info.clear()
                if mode == "RGBA":
                    # Fully transparent pixels may still store hidden RGB data.
                    transparent = pixels.getchannel("A").point([255] + [0]*255)
                    pixels.paste((0, 0, 0, 0), mask=transparent)
                output = BytesIO()
                pixels.save(output, "PNG", compress_level=3)
                return output.getvalue(), pixels.size
    except (OSError, ValueError, SyntaxError, EOFError, Image.DecompressionBombError):
        raise HTTPException(422, "无法生成分享副本。请检查图片格式和尺寸。") from None


def thumbnail(data):
    from PIL import Image, ImageOps
    digest = hashlib.sha256(data).digest()
    with _preview_lock:
        if digest in _previews:
            _previews.move_to_end(digest)
            return _previews[digest]
    with decode_slots, Image.open(BytesIO(data)) as image:
        image.thumbnail((480, 480), Image.Resampling.LANCZOS)
        image = ImageOps.exif_transpose(image)
        image.info.clear()
        output = BytesIO()
        image.save(output, "WEBP", quality=83, method=3)
    payload = output.getvalue()
    with _preview_lock:
        _previews[digest] = payload
        if len(_previews) > 128:
            _previews.popitem(last=False)
    return payload
