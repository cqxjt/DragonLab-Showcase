"""Local, independent SQLite storage. An indexed image is never itself a selection."""
import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from fastapi import HTTPException

from . import catalog


def dump(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def empty():
    return {"revision": 0, "marks": {}, "library": {}, "task": {"title": "", "prompt": "", "refs": []}}


def conflict():
    raise HTTPException(409, "草稿已在另一页更改。请刷新后核对选图。")


class Store:
    def __init__(self, db: Path, root: Path):
        self.path = db.with_name(db.stem + ".materials.sqlite3")
        self.root = root
        self.builtins = {row["id"]: row for row in catalog.inventory(root)}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.path.is_symlink() or self.path.is_junction():
            raise HTTPException(409, "素材数据目录不支持链接。")
        with self.connect() as con:
            con.executescript("""
                CREATE TABLE IF NOT EXISTS workspace(id INTEGER PRIMARY KEY CHECK(id=1), body TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS originals(digest TEXT PRIMARY KEY, body BLOB NOT NULL);
                CREATE TABLE IF NOT EXISTS candidates(id TEXT PRIMARY KEY, body TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS tasks(id TEXT PRIMARY KEY, body TEXT NOT NULL);
            """)
            con.execute("INSERT OR IGNORE INTO workspace VALUES(1,?)", (dump(empty()),))

    @contextmanager
    def connect(self, writing=False):
        con = sqlite3.connect(self.path, timeout=10)
        try:
            with con:
                con.execute("BEGIN IMMEDIATE" if writing else "BEGIN")
                yield con
        finally:
            con.close()

    @staticmethod
    def _state(con):
        return json.loads(con.execute("SELECT body FROM workspace WHERE id=1").fetchone()[0])

    def _rows(self, con):
        added = con.execute("SELECT id,body FROM candidates ORDER BY rowid DESC")
        return {i: json.loads(s) for i, s in added} | self.builtins

    def _snapshot(self, con):
        state = {k: v for k, v in self._state(con).items() if not k.startswith("_")}
        stored = {k for k, in con.execute("SELECT digest FROM originals")}
        items = []
        for item in self._rows(con).values():
            has_file = item["digest"] in stored or catalog.available(self.root, item)
            public = {k: v for k, v in item.items() if k != "path"}
            items.append(dict(public, available=has_file))
        history = [json.loads(s) for s, in con.execute("SELECT body FROM tasks ORDER BY rowid DESC")]
        return dict(state, items=items, history=history)

    def snapshot(self):
        with self.connect() as con:
            return self._snapshot(con)

    @staticmethod
    def _write(con, state, *, confirmed=None, removed=None):
        state["revision"] += 1
        state["_confirmed"] = confirmed
        state["_removed"] = removed
        con.execute("UPDATE workspace SET body=? WHERE id=1", (dump(state),))

    @staticmethod
    def _check(state, revision):
        if state["revision"] != revision:
            conflict()

    @staticmethod
    def _lookup(rows, key, digest):
        if key not in rows or rows[key]["digest"] != digest:
            raise HTTPException(422, "图像编号和指纹不匹配，请核对原图。")
        return rows[key]

    def _bytes(self, con, item):
        backup = con.execute("SELECT body FROM originals WHERE digest=?", (item["digest"],)).fetchone()
        if backup is None:
            return catalog.original(self.root, item)
        try:
            return catalog.verify(backup[0], item)
        except ValueError:
            raise HTTPException(409, "本机存档校验失败，请重新添加同一文件。") from None

    def image(self, key):
        with self.connect() as con:
            item = self._rows(con).get(key)
            if not item:
                raise HTTPException(404, "没有这张素材。")
            return self._bytes(con, item), item.get("mime", "image/png")

    def save(self, revision, marks, task):
        with self.connect(True) as con:
            state = self._state(con)
            self._check(state, revision)
            rows = self._rows(con)
            for key, mark in marks.items():
                self._lookup(rows, key, mark["digest"])
                if (key in state["library"] or mark["decision"] not in ("keep", "skip")
                        or mark["role"] not in (*catalog.ROLES, "仅收藏")
                        or mark["decision"] == "skip" and mark["role"] != "仅收藏"):
                    raise HTTPException(422, "请重新检查保留、略过和参考用途。")
            seen = set()
            for ref in task["refs"]:
                self._lookup(rows, ref["id"], ref["digest"])
                if ref["role"] not in catalog.ROLES or ref["id"] in seen:
                    raise HTTPException(422, "参考用途为空或选择了重复图片。")
                seen.add(ref["id"])
            state.update(marks=marks, task=task)
            self._write(con, state, removed=state.get("_removed"))
            return {"revision": state["revision"], "library": state["library"]}

    def confirm(self, revision, items):
        with self.connect(True) as con:
            state = self._state(con)
            # Only the immediately preceding, byte-for-byte equivalent operation can be retried.
            retry = {"revision": revision, "items": items}
            if state.get("_confirmed") == retry:
                return self._snapshot(con)
            self._check(state, revision)
            selected = {k: v["digest"] for k, v in state["marks"].items() if v["decision"] == "keep"}
            if not selected or len(selected) != len(items) or selected != {i["id"]: i["digest"] for i in items}:
                raise HTTPException(409, "入库清单和保留项不一致，请重新查看入选。")
            rows = self._rows(con)
            for key, digest in selected.items():
                item = self._lookup(rows, key, digest)
                data = self._bytes(con, item)
                con.execute("INSERT OR IGNORE INTO originals VALUES(?,?)", (digest, data))
                state["library"][key] = state["marks"].pop(key)
            self._write(con, state, confirmed=retry)
            return self._snapshot(con)

    def remove(self, revision, item):
        with self.connect(True) as con:
            state = self._state(con)
            self._check(state, revision)
            key = item["id"]
            mark = state["library"].pop(key, None)
            if not mark or mark["digest"] != item["digest"]:
                raise HTTPException(409, "这张图不在我的素材中。")
            self._write(con, state, removed={key: mark})
            return self._snapshot(con)

    def undo_remove(self, revision):
        with self.connect(True) as con:
            state = self._state(con)
            self._check(state, revision)
            if not state.get("_removed"):
                raise HTTPException(409, "没有可撤销的移出操作。")
            if state["_removed"].keys() & state["marks"].keys():
                raise HTTPException(409, "请先撤销这张图的草稿选择。")
            state["library"].update(state["_removed"])
            self._write(con, state)
            return self._snapshot(con)

    def upload(self, revision, data, meta):
        from .exports import validate_public_text
        validate_public_text(meta)
        with catalog.decode_slots:
            info = catalog.inspect_image(data)
        digest = info["digest"]
        with self.connect(True) as con:
            state = self._state(con)
            self._check(state, revision)
            rows = self._rows(con)
            parent = meta.get("parent")
            if parent:
                self._lookup(rows, parent["id"], parent["digest"])
            task = meta.get("task_id")
            if task and not con.execute("SELECT 1 FROM tasks WHERE id=?", (task,)).fetchone():
                raise HTTPException(422, "没有找到这份本机创作记录。")
            known = next((item for item in rows.values() if item["digest"] == digest), None)
            if known:
                key = known["id"]
                try:
                    self._bytes(con, known)
                    return dict(self._snapshot(con), status="duplicate", focus=key)
                except HTTPException:
                    # A deliberate re-link can only restore bytes with the original SHA-256.
                    status = "restored"
            else:
                status = "added"
                key = "local-" + digest
                item = dict(info, id=key, title=meta["title"], who=meta["who"], kind=meta["kind"],
                            author=meta.get("author") or "本机添加", group="新版本" if task or parent else "本机",
                            tags=meta.get("tags", ""), hint=meta.get("note") or "本机文件 · 使用权请自行核对",
                            pair="", lic="待核对", logo=None, link="", parent=parent, task_id=task)
                con.execute("INSERT INTO candidates VALUES(?,?)", (key, dump(item)))
            con.execute("INSERT OR REPLACE INTO originals VALUES(?,?)", (digest, data))
            self._write(con, state)
            return dict(self._snapshot(con), status=status, focus=key)

    def _build(self, con, rows, record):
        from .exports import build_zip

        def read(entry):
            item = rows.get(entry["id"])
            if not item or entry["digest"] != item["digest"]:
                raise HTTPException(409, "历史版本已变化，请找回指纹匹配的原件。")
            return self._bytes(con, item)
        return build_zip(record, read)

    def package(self, revision, kind):
        from .exports import manifest
        with self.connect(writing=kind == "task") as con:
            state = self._state(con)
            self._check(state, revision)
            rows = self._rows(con)
            task = state["task"] if kind == "task" else None
            refs = task["refs"] if task else [
                {"id": key, **mark} for key, mark in state["marks"].items() if mark["decision"] == "keep"
            ]
            entries = [(self._lookup(rows, r["id"], r["digest"]), r["role"]) for r in refs]
            record = manifest(entries, task)
            data = self._build(con, rows, record)
            if task:
                con.execute("INSERT INTO tasks VALUES(?,?)", (record["id"], dump(record)))
            return data, record.get("id")

    def reexport(self, task_id):
        with self.connect() as con:
            row = con.execute("SELECT body FROM tasks WHERE id=?", (task_id,)).fetchone()
            if not row:
                raise HTTPException(404, "找不到这份创作记录。")
            return self._build(con, self._rows(con), json.loads(row[0]))
