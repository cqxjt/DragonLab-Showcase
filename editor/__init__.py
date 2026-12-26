"""Optional development surface installed on the existing loopback-only app."""
import secrets
from functools import lru_cache
from importlib.util import find_spec
from typing import Annotated, Literal
from urllib.parse import unquote

from fastapi import APIRouter, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from . import catalog
from .store import Store

Key = Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]{1,80}$")]
Digest = Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
Label = Annotated[str, Field(min_length=1, max_length=60, pattern=r"^[^\p{Cc}\p{Cf}]+$")]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)


class Revision(Strict):
    revision: int = Field(ge=0)


class ImageRef(Strict):
    id: Key
    digest: Digest


class Use(ImageRef):
    role: Label


class Mark(Strict):
    decision: Literal["keep", "skip"]
    role: Label
    digest: Digest


class Task(Strict):
    title: str = Field(max_length=80)
    prompt: str = Field(max_length=4000)
    refs: list[Use] = Field(max_length=200)


class Draft(Revision):
    marks: dict[Key, Mark] = Field(max_length=4096)
    task: Task


class Confirm(Revision):
    items: list[ImageRef] = Field(min_length=1, max_length=4096)


class Remove(Revision):
    item: ImageRef


class Package(Revision):
    kind: Literal["task", "picks"]


class Reexport(Strict):
    id: Key


class ShareText(Strict):
    values: list[Annotated[str, Field(max_length=8192)]] = Field(max_length=4096)


class Artwork(Revision):
    title: Label
    who: Label
    kind: Literal["头像", "立绘", "三视图", "动作", "表情", "场景", "其他"]
    author: str = Field(default="", max_length=50)
    tags: str = Field(default="", max_length=120)
    note: str = Field(default="", max_length=200)
    parent: ImageRef | None = None
    task_id: Key | None = None


def install(app, root, db, token):
    web = root / "editor" / "web"
    if not find_spec("PIL") or not web.is_dir():
        return

    @lru_cache(maxsize=4)
    def workspace(file):
        return Store(file, root)

    def store():
        return workspace(db())

    router = APIRouter(prefix="/api/materials")

    @router.get("/session")
    def session():
        return {"token": token, "schema": "dragonlab-materials-1"}

    @router.get("/state")
    def state(request: Request):
        if not secrets.compare_digest(request.headers.get("x-dragonlab-request", "").encode(), token.encode()):
            raise HTTPException(403, "请刷新龙巢后重试。")
        return store().snapshot()

    @router.get("/image/{key}")
    def image(key: str, thumb: bool = False):
        data, _ = store().image(key)
        if thumb:
            return Response(catalog.thumbnail(data), media_type="image/webp")
        return Response(catalog.share_png(data)[0], media_type="image/png")

    @router.post("/check-share")
    def check_share(change: ShareText):
        from .exports import validate_public_text
        validate_public_text(change.values)
        return {"ok": True}

    @router.post("/draft")
    def draft(change: Draft):
        from .exports import validate_public_text
        validate_public_text([change.task.title, change.task.prompt])
        data = change.model_dump()
        return store().save(change.revision, data["marks"], data["task"])

    @router.post("/confirm")
    def confirm(change: Confirm):
        return store().confirm(change.revision, change.model_dump()["items"])

    @router.post("/remove")
    def remove(change: Remove):
        return store().remove(change.revision, change.item.model_dump())

    @router.post("/undo-remove")
    def undo_remove(change: Revision):
        return store().undo_remove(change.revision)

    @router.post("/upload")
    async def upload(request: Request):
        data = bytearray()
        async for chunk in request.stream():
            if len(data) + len(chunk) > catalog.MAX_BYTES:
                raise HTTPException(413, "单张图片最大 16 MB。")
            data.extend(chunk)
        try:
            raw = unquote(request.headers.get("x-dragonlab-art", ""), errors="strict")
            art = Artwork.model_validate_json(raw)
        except (ValidationError, ValueError):
            raise HTTPException(422, "请检查图片名称、角色和版本信息。") from None
        return await run_in_threadpool(lambda: store().upload(art.revision, bytes(data), art.model_dump()))

    def archive(data, key=None):
        headers = {"Content-Disposition": 'attachment; filename="DragonLab-materials.zip"'}
        if key:
            headers["X-DragonLab-Task"] = key
        return Response(data, media_type="application/zip", headers=headers)

    @router.post("/package")
    def package(change: Package):
        return archive(*store().package(change.revision, change.kind))

    @router.post("/reexport")
    def reexport(request: Reexport):
        return archive(store().reexport(request.id), request.id)

    app.include_router(router)

    @app.get("/")
    @app.get("/index.html")
    def lab():
        # Keep the player HTML free of editor links, dependencies and module checks.
        html = (root / "static" / "index.html").read_text("utf-8")
        tags = ('<link rel="stylesheet" href="/materials/entry.css">'
                '<script defer src="/materials/entry.js"></script>')
        return HTMLResponse(html.replace("</head>", tags + "</head>", 1))

    @app.get("/materials/")
    @app.get("/materials/index.html")
    def materials():
        return FileResponse(web / "index.html", headers={"X-Frame-Options": "SAMEORIGIN"})

    app.mount("/materials", StaticFiles(directory=web), name="materials")
