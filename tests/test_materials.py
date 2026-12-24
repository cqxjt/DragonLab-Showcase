"""Local editor contracts. No test writes to the developer's actual library."""
import hashlib
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from fastapi import HTTPException

from editor.store import Store

ROOT = Path(__file__).resolve().parents[1]


def ref(item, role=None):
    data = {key: item[key] for key in ("id", "digest")}
    if role:
        data["role"] = role
    return data


def choose(item, decision="keep", role="仅收藏"):
    return {"digest": item["digest"], "decision": decision, "role": role}


class Materials(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.db = self.base / "game.sqlite3"
        self.store = Store(self.db, ROOT)
        self.start = self.store.snapshot()
        self.items = [item for item in self.start["items"] if item["available"]]
        self.a, self.b, self.c, self.d = self.items[:4]

    def error(self, code, function, *args, **kwargs):
        with self.assertRaises(HTTPException) as exc:
            function(*args, **kwargs)
        self.assertEqual(exc.exception.status_code, code, exc.exception.detail)
        self.assertNotIn(str(ROOT), exc.exception.detail)
        self.assertNotIn(str(self.base), exc.exception.detail)

    def test_selection_and_conflicts(self):
        self.assertFalse(self.start["library"])
        self.assertFalse(self.start["marks"])
        self.assertNotIn(str(ROOT), json.dumps(self.start, ensure_ascii=False))
        self.assertTrue(all("path" not in item for item in self.items))
        self.assertEqual(len(self.items), len({item["digest"] for item in self.items}))
        marks = {self.a["id"]: choose(self.a, role="画风"), self.b["id"]: choose(self.b),
                 self.c["id"]: choose(self.c, "skip")}
        picks = [ref(self.a), ref(self.b)]
        self.error(409, self.store.confirm, 0, picks)
        saved = self.store.save(0, marks, self.start["task"])
        self.assertFalse(saved["library"])
        self.assertEqual(Store(self.db, ROOT).snapshot()["marks"], marks)
        self.error(409, self.store.save, 0, {}, self.start["task"])
        self.error(409, self.store.confirm, 1, [*picks, ref(self.d)])
        self.error(409, self.store.confirm, 1, [ref(self.a), ref(self.c)])
        self.error(409, self.store.confirm, 1, [ref(self.a), ref(self.a)])
        self.error(409, self.store.confirm, 1, [dict(ref(self.a), digest="0"*64), ref(self.b)])
        self.assertFalse(self.store.snapshot()["library"])
        result = self.store.confirm(1, picks)
        self.assertEqual(set(result["library"]), {self.a["id"], self.b["id"]})
        self.assertEqual(result["library"][self.a["id"]]["role"], "画风")
        self.assertEqual(set(result["marks"]), {self.c["id"]})
        self.assertEqual(self.store.confirm(1, picks)["revision"], 2)
        self.error(409, self.store.confirm, 1, [ref(self.c)])
        after = self.store.remove(2, ref(self.a))
        self.assertEqual(set(after["library"]), {self.b["id"]})
        self.error(409, self.store.confirm, 1, picks)
        self.assertEqual(self.store.undo_remove(3)["library"], result["library"])
        self.error(409, self.store.undo_remove, 4)
        self.assertFalse(self.db.exists(), "Selection must never open the game database")

    def test_reject_source_changes(self):
        from editor.catalog import inventory
        import shutil
        root = self.base / "project"
        first, second = [row for row in inventory(ROOT) if row["path"].startswith("static/")][:2]
        for row in (first, second):
            out = root / row["path"]
            out.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / row["path"], out)
        store = Store(self.db, root)
        store.save(0, {x["id"]: choose(x) for x in (first, second)}, self.start["task"])
        picks = [ref(first), ref(second)]
        out.write_bytes(b"not a real png")
        self.error(409, store.confirm, 1, picks)
        self.assertFalse(store.snapshot()["library"])
        out.unlink()
        self.error(409, store.confirm, 1, picks)
        self.assertEqual(len(store.snapshot()["marks"]), 2)
        shutil.copyfile(ROOT / second["path"], out)
        store.confirm(1, picks)
        out.unlink()
        self.assertEqual(hashlib.sha256(store.image(second["id"])[0]).hexdigest(), second["digest"])

    def test_unregistered_and_invalid(self):
        self.error(404, self.store.image, "../app.py")
        self.error(422, self.store.save, 0, {"bogus": choose(self.a)}, self.start["task"])
        self.error(422, self.store.save, 0, {self.a["id"]: choose(self.b)}, self.start["task"])
        self.assertFalse(self.store.snapshot()["marks"])

    def test_undo_after_editing_and_reverting_a_draft(self):
        self.store.save(0, {self.a["id"]: choose(self.a)}, self.start["task"])
        original = self.store.confirm(1, [ref(self.a)])
        self.store.remove(2, ref(self.a))
        self.store.save(3, {self.b["id"]: choose(self.b)}, self.start["task"])
        self.store.save(4, {}, self.start["task"])
        self.assertEqual(self.store.undo_remove(5)["library"], original["library"])
        self.store.remove(6, ref(self.a))
        self.store.save(7, {self.a["id"]: choose(self.a, "skip")}, self.start["task"])
        self.error(409, self.store.undo_remove, 8)
        self.assertFalse(self.store.snapshot()["library"])

    def test_private_text_in_exports(self):
        text = r"参考 C:\Users\tester\demo\ref.png 的颜色"
        task = {"title": "色彩样稿", "prompt": text, "refs": [ref(self.a, "画风")]}
        self.store.save(0, {}, task)
        self.error(422, self.store.package, 1, "task")
        self.assertFalse(self.store.snapshot()["history"])
        for i, path in enumerate(["file:///E:/work/art", r"\\home\images\my.png",
                                  "/Users/user/Private", "/home/user/private", "sk-test-value1234567890"]):
            self.store.save(i+1, {}, dict(task, prompt="提取配色", title=path))
            self.error(422, self.store.package, i+2, "task")
        meta = {"title": "预览稿", "who": "GPT", "kind": "头像", "note": text}
        self.error(422, self.store.upload, 6, self.png(), meta)
        self.store.save(6, {}, dict(task, prompt="白银发，淡紫瞳。来源 https://example.org/art/1"))
        self.assertTrue(self.store.package(7, "task")[1])

    def png(self, rgb=(46, 119, 108)):
        from PIL import Image
        result = io.BytesIO()
        Image.new("RGB", (64, 96), rgb).save(result, "PNG")
        return result.getvalue()

    def test_upload_validation(self):
        meta = {"title": "上色稿", "who": "GPT", "kind": "立绘", "parent": ref(self.a)}
        self.error(422, self.store.upload, 0, b"<svg><script/></svg>", meta)
        self.error(422, self.store.upload, 0, self.png()[:50], meta)
        self.error(413, self.store.upload, 0, b"x"*(16*1024*1024+1), meta)
        self.error(422, self.store.upload, 0, self.png(), dict(meta, parent=ref(self.a) | {"id": "bogus"}))
        self.error(422, self.store.upload, 0, self.png(), dict(meta, task_id="task-unknown"))
        image = self.png()
        first = self.store.upload(0, image, meta)
        self.assertEqual(first["status"], "added")
        self.assertFalse(first["library"] or first["marks"])
        row = first["items"][0]
        self.assertEqual(row["parent"], ref(self.a))
        self.assertEqual(row["lic"], "待核对")
        self.assertEqual(self.store.image(row["id"])[0], image)
        dupe = self.store.upload(1, image, dict(meta, title="副本"))
        self.assertEqual(dupe["status"], "duplicate")
        self.assertEqual(dupe["revision"], 1)
        self.assertEqual(dupe["focus"], row["id"])
        second = self.store.upload(1, self.png((201, 17, 159)), meta)
        self.assertEqual(len(second["items"]), len(self.start["items"])+2)
        self.assertNotEqual(second["items"][0]["id"], row["id"])

    def test_export_and_history(self):
        a, b = self.a, self.b
        task = {"refs": [ref(a, "脸部"), ref(b, "动作")], "title": "回眸", "prompt": "看向对方"}
        self.error(422, self.store.package, 0, "task")
        self.error(422, self.store.save, 0, {}, dict(task, refs=[ref(a, "仅收藏")]))
        self.error(422, self.store.save, 0, {}, dict(task, refs=[ref(a, "脸部"), ref(a, "画风")]))
        self.store.save(0, {a["id"]: choose(a)}, task)
        archive, record = self.store.package(1, "picks")
        self.assertFalse(record)
        with zipfile.ZipFile(io.BytesIO(archive)) as z:
            self.assertEqual(sum(name.startswith("images/") for name in z.namelist()), 1)
            self.assertNotIn("prompt.txt", z.namelist())
        self.store.confirm(1, [ref(a)])
        archive, record = self.store.package(2, "task")
        with zipfile.ZipFile(io.BytesIO(archive)) as z:
            manifest = json.loads(z.read("manifest.json"))
            self.assertEqual(record, manifest["id"])
            self.assertEqual([i["role"] for i in manifest["items"]], ["脸部", "动作"])
            self.assertEqual([i["id"] for i in manifest["items"]], [a["id"], b["id"]])
            self.assertIn("看向对方", z.read("prompt.txt").decode())
            self.assertNotIn("path", manifest["items"][0])
            self.assertNotIn(str(ROOT), z.read("manifest.json").decode())
            self.assertEqual(sum(name.startswith("images/") for name in z.namelist()), 2)
            for item in manifest["items"]:
                self.assertEqual(hashlib.sha256(z.read(item["file"])).hexdigest(), item["digest"])
        self.store.save(2, {}, self.start["task"])
        after = self.store.snapshot()
        self.assertEqual(after["history"][0]["prompt"], "看向对方")
        self.assertEqual(list(after["library"]), [a["id"]])
        self.assertEqual(after["task"]["refs"], [])
        self.assertEqual(self.store.reexport(record), archive)
        self.error(404, self.store.reexport, "task-unknown")
        result = self.store.upload(3, self.png(), {"title": "回眸稿", "who": "GPT", "kind": "头像", "task_id": record})
        self.assertEqual(result["items"][0]["task_id"], record)
        self.assertEqual(list(result["library"]), [a["id"]])

    def test_history_survives_missing_reference(self):
        store = Store(self.db, self.base / "absent")
        task = {"refs": [ref(self.a, "服装")], "prompt": "保留剪裁", "title": "裙装"}
        self.store.save(0, {}, task)
        _, key = self.store.package(1, "task")
        self.error(409, store.reexport, key)
        self.assertEqual(store.snapshot()["history"][0]["items"][0]["digest"], self.a["digest"])
        content, _ = self.store.image(self.a["id"])
        restored = store.upload(1, content, {"title": "原件", "who": "GPT", "kind": "立绘"})
        self.assertEqual(restored["status"], "restored")
        self.assertFalse(restored["library"])
        self.assertTrue(store.reexport(key))

    def test_local_endpoints_and_boundaries(self):
        from unittest.mock import patch
        from fastapi.testclient import TestClient
        import app
        with patch.object(app, "DB", self.db), TestClient(app.app, base_url="http://127.0.0.1") as client:
            origin = "/api/materials/"
            headers = {"X-DragonLab-Request": app.UI_TOKEN}
            self.assertEqual(client.get(origin+"session").status_code, 200)
            self.assertEqual(client.get(origin+"state").status_code, 403)
            self.assertEqual(client.get(origin+"state", headers=headers).status_code, 200)
            self.assertEqual(client.get(origin+"session", headers={"Origin": "https://example.com"}).status_code, 403)
            self.assertEqual(client.post(origin+"confirm", json={"revision": 0}).status_code, 403)
            self.assertEqual(client.post(origin+"confirm", headers=headers, json={"revision": 0, "items": [],
                             "url": "http://example.com"}).status_code, 422)
            self.assertEqual(client.get(origin+"image/app.py").status_code, 404)
            pic = client.get(origin+"image/"+self.a["id"]+"?thumb=true")
            self.assertEqual(pic.status_code, 200)
            self.assertEqual(pic.headers["content-type"], "image/webp")
            from PIL import Image
            self.assertLessEqual(max(Image.open(io.BytesIO(pic.content)).size), 480)
            self.assertEqual(client.post(origin+"upload", headers=headers, content=b"x"*(16*1024*1024+1)).status_code, 413)
            bad = client.post(origin+"upload", headers={**headers, "X-DragonLab-Art": '{"path":"C:/fake"}'}, content=self.png())
            self.assertEqual(bad.status_code, 422)
            self.assertNotIn("fake", bad.text)
            self.assertEqual(client.get("/").headers["x-frame-options"], "DENY")
