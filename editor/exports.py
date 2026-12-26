"""Keep local originals and history separate from shareable, re-rendered images."""
import hashlib
import io
import json
import re
import unicodedata
from datetime import datetime
from pathlib import Path
from urllib.parse import unquote
from uuid import uuid4
from zipfile import ZipFile, ZipInfo

from fastapi import HTTPException

from privacy import private_text
from . import catalog

CREDITS = Path(__file__).with_name("credits")
EXTENSIONS = {"image/png": "png", "image/webp": "webp", "image/jpeg": "jpg"}
MAX_PACKAGE_BYTES = 192 * 1024 * 1024
SHARE_FIELDS = ("id", "title", "who", "kind", "role", "author", "group", "lic", "logo", "link", "hint")

# These checks reduce accidental sharing. They cannot identify people in pixels.
PRIVATE_TEXT = re.compile(
    r"(?<![a-z])[a-z]:[\\/]|file://|\\\\[^\\/\s]+[\\/]|"
    r"%(?:userprofile|appdata|localappdata|homedrive|temp)%|~/|"
    r"(?<![a-z0-9.])/(?:users|home|private|tmp|mnt|var|volumes|root|storage|etc)/|"
    r"(?<![a-z0-9])(?:gh[pousr]_|github_pat_|xox[baprs]-|glpat-|AIza|AKIA)[a-z0-9_-]{12,}|"
    r"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----|"
    r"(?:api[-_ ]?key|access[-_ ]?token|refresh[-_ ]?token|token|password|passwd|secret|"
    r"authorization|cookie|签名密钥|密码|密钥)[\"']?\s*[:=]|"
    r"(?:https?://)[^/\s]+@|[?&](?:key|sig|signature|auth|code|x-amz-signature)=|"
    r"[\w.+-]\s*@\s*[\w-]+(?:\.[\w-]+)+|"
    r"(?<![a-z0-9])(?:\+?86[ -]?)?1[3-9](?:[ -]?[0-9]){9}(?![a-z0-9])|"
    r"(?<![a-z0-9])\d{17}[\dx](?![a-z0-9])|"
    r"(?:微信号?|wechat|wxid|QQ号?|电话|手机|联系方式)\s*[:=]?\s*[a-z0-9_+.-][a-z0-9_+. -]{4,}",
    re.IGNORECASE)


def validate_public_text(data):
    if isinstance(data, str):
        value = unicodedata.normalize("NFKC", unquote(data))
        visible = "".join(c for c in value if unicodedata.category(c) != "Cf")
        if PRIVATE_TEXT.search(visible) or private_text(visible):
            raise HTTPException(422, "内容可能含联系方式、证件号、本机路径或密钥。请检查名称、来源、备注和创作说明。")
    elif isinstance(data, (dict, list)):
        for value in data.values() if isinstance(data, dict) else data:
            validate_public_text(value)


def manifest(entries, task=None):
    items = []
    for index, (row, role) in enumerate(entries, 1):
        item = {k: v for k, v in row.items() if k != "path"}
        ext = EXTENSIONS[item.get("mime", "image/png")]
        item.update(role=role, file=f'images/{index:03}-{item["digest"][:12]}.{ext}')
        items.append(item)
    result = {
        "schema": "dragonlab-task-1" if task else "dragonlab-picks-1",
        "created": datetime.now().astimezone().isoformat(timespec="seconds"),
        "items": items
    }
    if task:
        result.update(id="task-" + uuid4().hex, title=task["title"] or "未命名创作",
                      prompt=task["prompt"], version=1)
    return result


def build_zip(record, read):
    if not record["items"]:
        raise HTTPException(422, "请先添加至少一张参考图或保留一张素材。")
    if sum(row["bytes"] for row in record["items"]) > MAX_PACKAGE_BYTES:
        raise HTTPException(413, "这组原图超过 192 MB，请分批导出。")
    # Do not mutate the record used by the local history and repeat exports.
    public = {k: record[k] for k in ("schema", "id", "title", "prompt", "version") if k in record}
    public["items"] = [{k: row[k] for k in SHARE_FIELDS if k in row} for row in record["items"]]
    validate_public_text(public)
    credits = ["龙巢素材来源与使用说明", "分享图已按原始方向转为 PNG，未复制原图元数据。",
               "请保留署名和许可，并核对画面内容、素材授权与品牌权利。", ""]
    roles = []
    licenses = set()
    buffer = io.BytesIO()
    with ZipFile(buffer, "w") as archive:
        def add(name, data):
            archive.writestr(ZipInfo(name), data)
        total = 0
        for index, (row, item) in enumerate(zip(record["items"], public["items"]), 1):
            data, (width, height) = catalog.share_png(read(row))
            total += len(data)
            if total > MAX_PACKAGE_BYTES:
                raise HTTPException(413, "分享图片超过 192 MB，请分批导出。")
            digest = hashlib.sha256(data).hexdigest()
            item.update(file=f"images/{index:03}-{digest[:12]}.png", mime="image/png", w=width, h=height,
                        bytes=len(data), digest=digest, source_digest=row["digest"])
            add(item["file"], data)
            roles.append(f'{item["file"]} ｜ {item["role"]} ｜ {item["who"]} · {item["title"]}')
            credits += [roles[-1], f'{item["author"]} · {item["lic"]} · {item["group"]}',
                        item["hint"], item.get("link", "")]
            licenses.add(item["lic"])
            if item["logo"] is not False:
                credits.append("可能涉及产品标志，请单独核对使用范围。")
            credits.append("")
        if "CC BY 4.0" in licenses:
            credits += ["小叶子XIYZ《AI娘人设图》 · https://space.bilibili.com/372185270",
                        "署名 4.0 国际许可协议 https://creativecommons.org/licenses/by/4.0/",
                        "适配版由龙巢以 AI 辅助重绘正面人物、移除标志并补画局部细节。",
                        "原作者开放的范围不含产品 Logo。对外使用请注明作者、来源、许可和改动。"]
        if "MIT" in licenses:
            credits += ["喵了个猫了个咪了个猫制作，角色设计参考小叶子XIYZ。",
                        "保留社区包 MIT 许可与署名。品牌标志权利需另行核对。"]
            add("licenses/arena-MIT.txt", (CREDITS / "arena-MIT.txt").read_bytes())
        if licenses - {"MIT", "CC BY 4.0"}:
            credits += ["项目生成稿或本机添加的内容尚未核实商业使用权。"]
        if record.get("id"):
            prompt = [record["title"], "", "请按以下分工使用参考图。", *roles,
                      "", record["prompt"], "", "只采用指定参考特征，请勿照搬原图中的标志和文字。"]
            add("prompt.txt", "\n".join(prompt))
        add("sources.txt", "\n".join(credits))
        add("manifest.json", json.dumps(public, ensure_ascii=False, indent=2, sort_keys=True))
    return buffer.getvalue()
