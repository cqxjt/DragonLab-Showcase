"""The program runs with an empty optional directory. Only approved local assets can load."""
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
import app


class Artwork(unittest.TestCase):
    def setUp(self):
        tmp=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(app,"DB",tmp/"arena.db"))
        self.root=tmp/"images"
        self.enterContext(patch.object(app.portrait_pack,"ROOT",self.root))
        self.client=self.enterContext(TestClient(app.app,base_url="http://127.0.0.1:8731"))

    def test_no_resource_pack_required_and_no_files_outside_manifest(self):
        self.assertFalse(self.client.get("/api/config").json()["arena_pack"])
        self.assertEqual(self.client.get("/api/portraits/arena/astra-suit.png").status_code,404)
        self.assertEqual(self.client.get("/characters/gallery/rice.png").status_code,200)
        self.assertEqual(self.client.get("/characters/gallery/rice-poses.png").status_code,200)
        self.assertEqual(self.client.get("/characters/gallery/jade-dragon.png").status_code,200)
        for look,response in (("jade","snack"),("rice","star")):
            sources=set()
            for outcome in ("win","draw","loss",response):
                sheet=self.client.get(f"/characters/motions/{look}-{outcome}.png")
                self.assertEqual(sheet.status_code,200)
                self.assertEqual(sheet.content[:8],b"\x89PNG\r\n\x1a\n")
                self.assertEqual(sheet.content[25],6)  # truecolor with alpha
                # duet.js uses two rows and columns of 627 px cels.
                self.assertEqual(int.from_bytes(sheet.content[16:20],"big"),1254)
                self.assertEqual(sheet.content[16:20],sheet.content[20:24])
                sources.add(hashlib.sha256(sheet.content).digest())
            self.assertEqual(len(sources),4)
        self.assertEqual(self.client.get("/lake.svg").status_code,200)
        self.root.mkdir()
        (self.root/"unlisted.png").write_bytes(b"do not serve")
        self.assertEqual(self.client.get("/api/portraits/arena/unlisted.png").status_code,404)
        self.assertEqual(self.client.get("/api/portraits/arena/%2E%2E%2Farena.db").status_code,404)
        self.assertNotIn("do not serve",self.client.get("/api/portraits/arena/unlisted.png").text)

    def test_verify_pack_and_require_its_license(self):
        self.root.mkdir()
        files={"astra-suit.png":b"demo","LICENSE.txt":b"MIT","NOTICE.txt":b"credit"}
        with patch.object(app.portrait_pack,"DIGESTS",{n:hashlib.sha256(v).hexdigest() for n,v in files.items()}):
            for k,v in files.items():
                (self.root/k).write_bytes(v)
            self.assertTrue(self.client.get("/api/config").json()["arena_pack"])
            url="/api/portraits/arena/astra-suit.png"
            self.assertEqual(self.client.get(url).content,b"demo")
            (self.root/"astra-suit.png").write_bytes(b"fake")
            self.assertEqual(self.client.get(url).status_code,404)
            (self.root/"LICENSE.txt").unlink()
            self.assertFalse(self.client.get("/api/config").json()["arena_pack"])
