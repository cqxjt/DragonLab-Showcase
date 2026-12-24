"""Write a deterministic archive of exactly one reviewed set, using safe filenames."""
import io
import json
import re
from datetime import datetime
from pathlib import Path
from uuid import uuid4
from zipfile import ZipFile, ZipInfo

from fastapi import HTTPException

CREDITS = Path(__file__).with_name("credits")
EXTENSIONS = {"image/png": "png", "image/webp": "webp", "image/jpeg": "jpg"}

# Catch common accidental pastes in user-authored captions and instructions.
# The exported original always keeps its exact bytes and content fingerprint.
PRIVATE_TEXT = re.compile(
    r"(?<![a-z])[a-z]:[\\/]|file://|\\\\[^\\/\s]+[\\/]|"
    r"(?:^|[\s(\"'=“（])/(?:users|home|private|tmp|mnt|var|volumes|root|storage|etc)/|"
    r"\bsk-[a-z0-9_-]{12,}|\bbearer\s+[a-z0-9._-]{12,}|"
    r"\b(?:openai|deepseek)_api_key\s*=",
    re.IGNORECASE)


def validate_public_text(data):
    for value in data.values():
        if isinstance(value, str) and PRIVATE_TEXT.search(value):
            raise HTTPException(422, "内容可能含本机路径或密钥。请检查名称、来源、备注和创作说明。")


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
    validate_public_text(record)
    for item in record["items"]:
        validate_public_text(item)
    if not record["items"]:
        raise HTTPException(422, "请先添加至少一张参考图或保留一张素材。")
    if sum(row["bytes"] for row in record["items"]) > 192 * 1024 * 1024:
        raise HTTPException(413, "这组原图超过 192 MB，请分批导出。")
    credits = ["龙巢素材来源与使用说明", "本清单仅记录所选原件。对外使用前请独立核对素材和品牌权利。", ""]
    roles = []
    licenses = set()
    buffer = io.BytesIO()
    with ZipFile(buffer, "w") as archive:
        def add(name, data):
            archive.writestr(ZipInfo(name), data)
        for item in record["items"]:
            add(item["file"], read(item))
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
                        "原图未修改。适配版由龙巢以 AI 辅助重绘正面人物、移除标志并补画局部细节。",
                        "原作者开放的范围不含产品 Logo。对外使用请注明作者、来源、许可和改动。"]
        if "MIT" in licenses:
            credits += ["喵了个猫了个咪了个猫制作，角色设计参考小叶子XIYZ。",
                        "社区包原图未改动，保留 MIT 许可与署名。品牌标志权利需另行核对。"]
            add("licenses/arena-MIT.txt", (CREDITS / "arena-MIT.txt").read_bytes())
        if licenses - {"MIT", "CC BY 4.0"}:
            credits += ["项目生成稿或本机添加的内容尚未核实商业使用权。"]
        if record.get("id"):
            prompt = [record["title"], "", "请按以下分工使用参考图。", *roles,
                      "", record["prompt"], "", "只采用指定参考特征，请勿照搬原图中的标志和文字。"]
            add("prompt.txt", "\n".join(prompt))
        add("sources.txt", "\n".join(credits))
        add("manifest.json", json.dumps(record, ensure_ascii=False, indent=2, sort_keys=True))
    return buffer.getvalue()
