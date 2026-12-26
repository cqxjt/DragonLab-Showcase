"""Real Chrome and the existing ASGI app. Run with system Python and Playwright."""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
URL = "http://127.0.0.1:18741"


def share_checks(page, snapshot):
    """Exercise only built-in art. No optional reference pack is required."""
    from playwright.sync_api import expect
    page.goto(URL + "/materials/")
    saved = page.locator("#save")
    expect(saved).to_have_attribute("data-state", "saved")
    key = "jade"
    button = lambda action: page.locator(f'dialog[open] [data-act="{action}"]').last
    page.locator(f'#gallery [data-id="{key}"] .check').click()
    page.locator("#finish").click()
    page.locator(f'[data-role="{key}"]').select_option("脸部")
    expect(saved).to_have_attribute("data-state", "saved")
    with page.expect_download() as pick:
        button("json").click()
    assert json.loads(pick.value.path().read_bytes())["items"][0]["id"] == key
    button("add-refs").click()
    page.locator("#task-title").fill("新画稿")
    prompt = page.locator("#prompt")
    prompt.fill("仅参考动作")
    expect(saved).to_have_attribute("data-state", "saved")
    with page.expect_download() as download:
        button("export-task").click()
    with ZipFile(download.value.path()) as z:
        manifest = z.read("manifest.json")
        item = json.loads(manifest)["items"][0]
        raw = z.read(item["file"])
        assert item["id"] == key and item["digest"] == hashlib.sha256(raw).hexdigest()
        assert item["source_digest"] != item["digest"] and b"caBX" not in raw
    expect(page.locator("#creator .message")).to_contain_text("已导出")
    button("clear-task").click()
    button("close").click()
    expect(saved).to_have_attribute("data-state", "saved")
    page.locator("#add").click()
    button("list-tab").click()
    page.locator("#manifest-file").set_input_files({"name": "manifest.json", "mimeType": "application/json",
                                                  "buffer": manifest})
    button("read-list").click()
    expect(prompt).to_have_value("仅参考动作")
    expect(saved).to_have_attribute("data-state", "saved")

    downloads = []
    page.on("download", lambda dl: downloads.append(dl))
    with page.expect_response("**/api/materials/draft") as private_draft:
        prompt.fill("demo@example.invalid")
    assert private_draft.value.status == 422
    expect(saved).to_have_attribute("data-state", "failed")
    assert "example.invalid" not in snapshot()["task"]["prompt"]
    with page.expect_response("**/api/materials/check-share") as blocked:
        button("copy").click()
    assert blocked.value.status == 422
    expect(page.locator("#creator .message")).to_contain_text("联系方式")
    with page.expect_response("**/api/materials/draft") as draft_retry:
        button("export-task").click()
    assert draft_retry.value.status == 422
    expect(page.locator("#creator .message")).to_contain_text("联系方式")
    assert not downloads and len(snapshot()["history"]) == 1
    prompt.fill("安全的创作说明")
    expect(saved).to_have_attribute("data-state", "saved")
    assert snapshot()["task"]["prompt"] == "安全的创作说明"

    # Emulate a connection failure with a private draft still in the tab.
    page.route("**/api/materials/draft", lambda r: r.abort())
    prompt.fill("demo@example.invalid 仅本机保留")
    expect(page.locator("#conflict")).to_be_visible()
    for offline in (False, True):
        if offline:
            page.route("**/api/materials/check-share", lambda r: r.abort())
        with page.expect_download() as backup:
            page.locator('#conflict [data-act="rescue"]').click()
        data = backup.value.path().read_bytes()
        assert b"example.invalid" not in data
        assert set(json.loads(data)["task"]) == {"refs"}
        assert json.loads(data)["task"]["refs"][0]["id"] == key
        expect(page.locator("#conflict .message")).to_contain_text("未写入名称和说明")
    print("PASS: checked selection, image metadata, ZIP reimport, private prompt and offline draft")


def exercise(tmp):
    from playwright.sync_api import expect, sync_playwright
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome")
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, service_workers="block")
        page = ctx.new_page()
        page.set_default_timeout(6000)
        errors, writes = [], []
        page.on("pageerror", lambda e: errors.append(str(e)))

        def route(r):
            req = r.request
            if not req.url.startswith(URL + "/"):
                errors.append("external request")
                return r.abort()
            if req.method != "GET" and not req.url.startswith(URL + "/api/materials/"):
                writes.append(req.url)
            r.continue_()
        ctx.route("**/*", route)
        headers = {"X-DragonLab-Request": ctx.request.get(URL + "/api/materials/session").json()["token"]}
        def snapshot():
            return ctx.request.get(URL + "/api/materials/state", headers=headers).json()
        def match():
            return ctx.request.get(URL + "/api/matches/1").json()
        def shot(name):
            if "--review" in sys.argv:
                page.evaluate("""async () => {
                    const top = document.querySelector('dialog[open]') || document;
                    const visible = Array.from(top.querySelectorAll('img')).filter(i=>{
                        const r=i.getBoundingClientRect();
                        return r.width && r.top<innerHeight && r.bottom>0;
                    });
                    await Promise.all(visible.map(i=>i.decode()));
                }""")
                page.screenshot(path=ROOT / "data" / ("materials-" + name + ".png"), animations="disabled")
        loc = page.locator
        def click(selector):
            loc(selector).first.click()
        def act(action, within=""):
            click(f'{within} [data-act="{action}"]')
        def saved():
            expect(loc("#save")).to_have_attribute("data-state", "saved")
        def card(key):
            return f'#gallery [data-id="{key}"]'
        def fits():
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
            assert loc("dialog[open]").evaluate_all("ds=>ds.every(d=>d.scrollWidth<=d.clientWidth+1)")
        before = match()
        assert not snapshot()["library"] and not snapshot()["marks"]
        if "--privacy-only" in sys.argv or not any(x["id"] == "x-gpt" for x in snapshot()["items"]):
            share_checks(page, snapshot)
            assert match() == before and not writes and not errors, (writes, errors)
            print("Optional reference-pack tests not run.")
            ctx.close()
            browser.close()
            return
        page.goto(URL + "/")
        click("#open-materials")
        frame = page.frame_locator("#materials-shell iframe")
        expect(frame.locator("#finish")).to_contain_text("入选 0")
        expect(frame.locator("#gallery article").first).to_be_visible()
        frame.locator("#detail .pic img").evaluate("image=>image.decode()")
        frame.locator("#back").click()
        expect(loc("#materials-shell")).to_have_count(0)
        click('nav [data-do="gallery"]')
        shot("wardrobe")
        for w in (320, 390, 720, 1024, 1280):
            page.set_viewport_size({"width": w, "height": 760})
            fits()
            assert loc("header .top").evaluate("el=>el.scrollWidth<=el.clientWidth+1"), w
        page.set_viewport_size({"width": 1440, "height": 900})
        click("#wardrobe [data-open-materials]")
        expect(frame.locator("#gallery article").first).to_be_visible()
        frame.locator("#detail .pic img").evaluate("image=>image.decode()")
        frame.locator("#back").click()
        expect(loc("#wardrobe")).to_be_visible()
        click('#wardrobe [data-art="close"]')
        assert match() == before and not writes
        shot("entry")
        page.goto(URL + "/materials/")
        saved()
        expect(loc("#gallery article")).to_have_count(len(snapshot()["items"]))
        fits()
        shot("desktop")
        for w, h in [(1280, 720), (1024, 768), (820, 840), (390, 844), (320, 640)]:
            page.set_viewport_size({"width": w, "height": h})
            fits()
            if w in (1024, 390):
                shot(str(w))
        page.set_viewport_size({"width": 1440, "height": 900})
        # Direct image taps change only the draft. The caption stays a preview target.
        for width in (1440, 390):
            page.set_viewport_size({"width":width,"height":850})
            click(card("x-gpt")+" .imgbox img")
            expect(loc("#finish")).to_contain_text("1",timeout=1500)
            expect(loc(card("x-gpt")+" .check")).to_have_attribute("aria-pressed","true")
            expect(loc("#light")).not_to_be_visible()
            saved()
            assert not snapshot()["library"] and set(snapshot()["marks"])=={"x-gpt"}
            if width==1440:
                page.keyboard.press("Space")
                expect(loc("#light")).to_be_visible(timeout=1500)
                page.keyboard.press("Escape")
                assert set(snapshot()["marks"])=={"x-gpt"}
                shot("selected")
                assert loc(card("x-gpt")+" .imgbox").evaluate("el=>el.scrollTop===0"), "portrait framing changed"
            click(card("x-gpt")+" .imgbox img")
            expect(loc("#finish")).to_contain_text("0")
            click("#detail .pic img")
            expect(loc("#finish")).to_contain_text("1")
            click("#detail .pic img")
            saved()
            assert not snapshot()["marks"] and not snapshot()["library"]
        page.set_viewport_size({"width":1440,"height":900})
        # No setting or preview can silently become a draft or a library item.
        act("pick", card("x-gpt"))
        act("pair", "#detail")
        expect(loc("#light .pair img")).to_have_count(2)
        shot("compare")
        page.keyboard.press("Escape")
        loc("#search").fill("小叶子 白龙娘")
        loc("#sel-group").select_option("适配")
        expect(loc("#gallery article")).to_have_count(1)
        click(card("x-gpt") + " .check")
        click("#reset")
        loc("#search").fill("肥鱼 小叶子")
        expect(loc("#gallery article")).to_have_count(2)
        act("pick", card("x-deepseek-sheet"))
        page.keyboard.press("2")
        click("#batch")
        expect(loc("#multi")).to_contain_text("1 张")
        act("keepBatch", "#multi")
        expect(loc("#finish")).to_contain_text("2")
        page.keyboard.press("Control+z")
        expect(loc("#finish")).to_contain_text("1")
        click(card("x-deepseek") + " .check")
        click("#reset")
        act("pick", card("jade"))
        page.keyboard.press("Space")
        expect(loc("#light")).to_be_visible()
        page.keyboard.press("ArrowRight")
        expect(loc("#light")).to_contain_text("饭团日常")
        page.keyboard.press("Escape")
        click("#finish")
        expect(loc("#chosen .pick")).to_have_count(2)
        act("close", "#collect")
        saved()
        assert not snapshot()["library"]
        loc("#detail .pic img").evaluate("image=>image.decode()")
        page.reload()
        saved()
        expect(loc("#finish")).to_contain_text("2")
        click("#finish")
        loc('[data-role="x-gpt"]').select_option("脸部")
        saved()
        shot("confirm")
        click("#confirm")
        expect(loc("#collect")).not_to_be_visible()
        assert set(snapshot()["library"]) == {"x-gpt", "x-deepseek"}
        assert set(snapshot()["marks"]) == {"x-deepseek-sheet"}
        click("#owned")
        expect(loc("#gallery article")).to_have_count(2)
        act("pick", card("x-gpt"))
        act("to-task", "#detail")
        click("#pending")
        act("pick", card("jade"))
        act("to-task", "#detail")
        click("#task")
        loc('[data-task-role="jade"]').select_option("画风")
        loc("#task-title").fill("青玉回眸")
        loc("#prompt").fill("回头看向对方，神情放松。")
        saved()
        shot("task")
        with page.expect_download() as dl:
            act("export-task", "#creator")
        file = tmp / "task.zip"
        dl.value.save_as(file)
        with ZipFile(file) as z:
            data = json.loads(z.read("manifest.json"))
            assert {row["id"]: row["role"] for row in data["items"]} == {"x-gpt": "脸部", "jade": "画风"}
            assert "小叶子XIYZ" in z.read("sources.txt").decode()
            for row in data["items"]:
                assert hashlib.sha256(z.read(row["file"])).hexdigest() == row["digest"]
        expect(loc("#creator")).to_contain_text("已导出")
        act("clear-task", "#creator")
        saved()
        assert not snapshot()["task"]["refs"]
        act("history", "#creator")
        expect(loc("#records")).to_contain_text("青玉回眸")
        act("reuse", "#records")
        expect(loc("#prompt")).to_have_value("回头看向对方，神情放松。")
        act("close", "#creator")
        saved()
        assert len(snapshot()["library"]) == 2
        click("#owned")
        act("remove-owned", "#detail")
        expect(loc("#gallery article")).to_have_count(1)
        click("#undo")
        expect(loc("#gallery article")).to_have_count(2)
        click("#pending")
        page.set_viewport_size({"width": 390, "height": 844})
        act("pick", card("x-gpt-sheet"))
        expect(loc("#light")).to_be_visible()
        fits()
        expect(loc("#light .image-source")).to_contain_text("小叶子XIYZ")
        expect(loc('#light [data-act="to-task"]')).to_be_visible()
        shot("mobile-view")
        page.keyboard.press("Escape")
        # A prototype manifest restores only a draft. Review must work from either tab.
        jade = next(r for r in snapshot()["items"] if r["id"] == "jade")
        picks = {"format": "dragonlab-picks-1", "items": [
            {"id": "jade", "sha256": jade["digest"], "role": "服装", "path": "ignore this"},
            {"id": "bogus", "sha256": "7"*64}]}
        click("#add")
        fits()
        shot("mobile-import")
        act("list-tab", "#importer")
        loc("#manifest-file").set_input_files({"name": "selection.json", "mimeType": "application/json",
                                              "buffer": json.dumps(picks).encode()})
        act("read-list", "#importer")
        expect(loc("#importer .message")).to_contain_text("bogus")
        saved()
        assert snapshot()["marks"]["jade"]["role"] == "服装"
        act("close", "#importer")
        click("#owned")
        click("#finish")
        fits()
        act("remove", "#collect")
        expect(loc("#chosen")).to_have_count(0)
        act("close", "#collect")
        saved()
        assert "jade" not in snapshot()["marks"]
        click("#task")
        fits()
        act("history", "#creator")
        fits()
        act("result", "#records")
        act("upload", "#importer")
        nested_message = loc("#importer .message").inner_text()
        loc("#image-file").set_input_files({"name": "bad.png", "mimeType": "image/png", "buffer": b"broken"})
        with page.expect_response("**/api/materials/upload") as bad:
            act("upload", "#importer")
        assert bad.value.status == 422
        expect(loc("#importer .message, #records .message").filter(has_text="PNG").first).to_be_attached()
        nested_failure = loc("#importer .message").inner_text()
        thumbnail = page.screenshot(clip={"x": 10, "y": 10, "width": 86, "height": 96})
        upload = {"name": "test.png", "mimeType": "image/png", "buffer": thumbnail}
        loc("#image-file").set_input_files(upload)
        loc("#art-title").fill('<b id="unsafe">回眸</b>')
        loc("#art-parent").select_option("jade")
        act("upload", "#importer")
        expect(loc("#importer")).not_to_be_visible()
        item = snapshot()["items"][0]
        assert item["parent"]["id"] == "jade" and item["task_id"] == data["id"]
        assert item["id"] not in snapshot()["library"] and item["id"] not in snapshot()["marks"]
        expect(loc("#unsafe")).to_have_count(0)
        expect(loc("#detail")).to_contain_text("回眸")
        click("#add")
        loc("#image-file").set_input_files(upload)
        act("upload", "#importer")
        expect(loc("#info")).to_contain_text("相同")
        assert len(snapshot()["items"]) == int(loc("#pending b").inner_text()) + 2
        # A stale window cannot override a more recent selection.
        stale = ctx.new_page()
        stale.goto(URL+"/materials/")
        expect(stale.locator("#save")).to_have_attribute("data-state", "saved")
        click(card(item["id"])+" .check")
        saved()
        stale.locator(card("jade")+" .check").click()
        expect(stale.locator("#conflict")).to_be_visible()
        assert "jade" not in snapshot()["marks"] and item["id"] in snapshot()["marks"]
        stale.locator('#conflict [data-act="reload"]').click()
        expect(stale.locator("#conflict")).not_to_be_visible()
        stale.locator("#detail .pic img").evaluate("image=>image.decode()")
        stale.close()
        # Restoring a stale draft must not replace a newer task or explicit skips.
        backup = {"format": "dragonlab-draft-1", "items": [
            {"id":"jade","digest":jade["digest"],"decision":"keep","role":"服装"},
            {"id":item["id"],"digest":item["digest"],"decision":"skip","role":"仅收藏"}],
            "task":{"title":"","prompt":"","refs":[]}}
        current = snapshot()["task"]
        assert current["prompt"]
        click("#add")
        act("list-tab", "#importer")
        loc("#manifest-file").set_input_files({"name":"old.json", "mimeType":"application/json",
                                              "buffer":json.dumps(backup).encode()})
        act("read-list", "#importer")
        expect(loc("#importer")).not_to_be_visible()
        saved()
        restored = snapshot()
        checks = {"prompts": current == restored["task"],
                  "decisions": restored["marks"][item["id"]]["decision"] == "keep",
                  "new": "jade" in restored["marks"],
                  "missing file": "请先选择" in nested_message, "invalid image": "PNG" in nested_failure}
        assert all(checks.values()), checks
        assert match() == before and not writes and not errors, (writes, errors)
        assert set(snapshot()["library"]) == {"x-gpt", "x-deepseek"}
        # Reuse the existing offline HTTP fixture to hold a pair of simulated
        # model requests in flight. The editor must not send a pause or new step.
        page.set_viewport_size({"width": 1440, "height": 900})
        loc("#detail .pic img").evaluate("image=>image.decode()")
        page.goto(URL + "/#live")
        click('[data-do="route-api"]')
        loc("#note-new").uncheck()
        with page.expect_response(lambda r: r.url == URL+"/api/matches" and r.request.method=="POST") as created:
            click('[data-do="create-live"]')
        target=URL+"/api/matches/"+str(created.value.json()["id"])
        click('[data-do="toggle"]')
        for _ in range(50):
            running=ctx.request.get(target).json()
            if running["live"]["busy"]:
                break
            time.sleep(.05)
        assert running["live"]["busy"]
        started=list(writes)
        click("#open-materials")
        expect(frame.locator("#save")).to_have_attribute("data-state","saved")
        frame.locator("#back").click()
        expect(loc("#materials-shell")).to_have_count(0)
        with page.expect_popup() as popup:
            page.evaluate("window.open('/materials/','_blank','popup,width=1140,height=800')")
        expect(popup.value.locator("#save")).to_have_attribute("data-state","saved")
        popup.value.locator("#detail .pic img").evaluate("image=>image.decode()")
        popup.value.close()
        assert page.evaluate("!document.hidden")
        assert writes==started and not errors, (writes,errors)
        after=ctx.request.get(target).json()
        assert after["revision"]==running["revision"] and after["live"]["busy"]
        with page.expect_response(target+"/pause"):
            click('[data-do="toggle"]')
        (tmp / "release").touch()
        page.get_by_text("已暂停",exact=True).wait_for()
        assert len((tmp/"calls.log").read_text("utf-8").splitlines())==2
        print("PASS: active match retained the same in-flight pair without implicit pause or step")
        ctx.close()
        browser.close()
        print("PASS: same-page entries, mobile, filtering, pair, undo, exact confirmation, mixed references, ZIP and history, no match writes")


if __name__ == "__main__":
    if "--serve" in sys.argv:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import browser_live
        browser_live.PORT=18741
        browser_live.serve(Path(sys.argv[-1]))
        sys.exit(0)
    with tempfile.TemporaryDirectory() as folder:
        env = {k: v for k, v in os.environ.items() if k.upper() not in ("OPENAI_API_KEY", "DEEPSEEK_API_KEY")}
        env["DRAGONLAB_DB"] = str(Path(folder) / "test.db")
        python = (sys.argv[sys.argv.index("--server-python") + 1] if "--server-python" in sys.argv
                  else ROOT / ".venv/Scripts/python.exe")
        with subprocess.Popen([python, "-I", "-B", "-X","utf8",Path(__file__),"--serve",folder],
                              env=env, cwd=ROOT) as server:
            try:
                opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
                for _ in range(100):
                    if server.poll() is not None:
                        raise RuntimeError("Isolated fixture failed to start")
                    try:
                        with opener.open(URL + "/api/materials/session", timeout=.5) as response:
                            if json.load(response)["schema"] == "dragonlab-materials-1":
                                break
                    except OSError:
                        pass
                    time.sleep(.1)
                else:
                    raise RuntimeError("Fixture not ready")
                exercise(Path(folder))
            finally:
                server.terminate()
                server.wait(timeout=10)
