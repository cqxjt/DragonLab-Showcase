"""Interactive persona, art library and no-cost comparison tests on a disposable server."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import urllib.request
from playwright.sync_api import sync_playwright,expect

ROOT=Path(__file__).resolve().parents[1]
URL="http://127.0.0.1:18739"


def exercise():
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel="chrome")
        page=browser.new_page(viewport={"width":1440,"height":940},service_workers="block")
        page.set_default_timeout(4000)
        get=page.locator
        errors=[]
        writes=[]
        page.on("pageerror",lambda e: errors.append(str(e)))
        def guard(route):
            req=route.request
            if not req.url.startswith(URL+"/"):
                errors.append("unexpected remote request")
                return route.abort()
            if req.method!="GET":writes.append((req.url.split("/api/")[-1],req.post_data))
            route.continue_()
        page.route("**/*",guard)
        def button(key):return get(f'[data-do="{key}"]:visible').first
        def command(key):return get(f'[data-card="{key}"]:visible').first
        def art(key):return get(f'[data-art="{key}"]:visible').first
        def shot(name):
            if "--review" in sys.argv:
                page.evaluate("Promise.all([...document.images].map(im=>im.decode().catch(()=>{})))")
                page.screenshot(path=str(ROOT/"data"/("cards-"+name+".png")),animations="disabled")
        def no_overflow(selector):
            assert get(selector).evaluate("el=>el.scrollWidth<=el.clientWidth+1"),selector
            assert page.evaluate("document.body.scrollWidth<=innerWidth+1")
        page.goto(URL+"/?panel=personas")
        expect(get("#profiles")).to_be_visible()
        assert get(".persona-card").count()==2
        expect(command("pure")).to_have_attribute("aria-pressed","true")
        assert not writes
        shot("pure")
        command("on").click()
        expect(get(".persona-card [role=switch][aria-checked=true]")).to_have_count(2)
        shot("both")
        for w,h in ((320,640),(390,844),(701,780),(801,720),(1024,720),(1280,650),(1366,768),(1536,910)):
            page.set_viewport_size({"width":w,"height":h})
            no_overflow("#profiles")
            assert get(".persona-card:visible").evaluate_all("cards=>cards.every(c=>c.clientWidth+1>=c.scrollWidth)")
            if w in [390,1366]:shot("both-"+str(w))
        page.set_viewport_size({"width":1440,"height":940})
        left=get(".persona-card").first
        right=get(".persona-card").last
        left.locator("[data-preset='1']").click()
        left.locator("input[name=title]").fill("测试观察员")
        left.locator("textarea").fill("喜欢听风声 <b>只有左方</b>")
        right.locator("[role=switch]").click()
        command("save").click()
        expect(get("#card-feedback")).to_contain_text("常用")
        assert len(writes)==1 and writes[-1][0]=="personas"
        command("round").click()
        command("apply").click()
        expect(get("#profiles")).to_have_count(0)
        assert len(writes)==2 and writes[-1][0]=="matches/1/personas"
        assert json.loads(writes[-1][1])["cards"][1] is None
        g=page.request.get(URL+"/api/matches/1").json()
        assert g["persona_log"][-1]["scope"]=="round" and g["revision"]==9
        assert get("#meta").inner_text().find("人设")>=0
        expect(get("#stage .badge").first).to_have_text("测试观察员")
        expect(get(".scene")).to_have_attribute("data-scene","settlement")
        expect(get("#stage .figure.jade")).to_have_count(1)
        expect(get("#stage .figure.visual")).to_have_count(1)
        page.reload()
        button("personas").click()
        expect(left.locator("input[name=title]")).to_have_value("测试观察员")
        assert get(".persona-card textarea b").count()==0
        expect(right.locator("[role=switch]")).to_have_attribute("aria-checked","false")
        command("close").click()
        page.select_option("#speed","4")
        button("step").click()
        expect(get("#timeline button.current")).to_contain_text("5")
        expect(get(".scene")).to_have_attribute("data-scene","lake")
        expect(get("#stage .speech")).to_have_count(2)
        assert get("#stage .speech").all_text_contents()==get("#log article:last-child .speaking p").all_text_contents()
        assert not get("#stage .verdict, #stage .motion, #event-cue").count()
        page.wait_for_function("()=>!document.querySelector('#stage .mode.live')")
        expect(get(".scene")).to_have_attribute("data-scene","settlement")
        expect(get("#stage .speech")).to_have_count(0)
        expect(get("#stage .verdict")).to_have_count(2)
        g=page.request.get(URL+"/api/matches/1").json()
        assert g["rounds"][4]["actions"][0]=="D"
        assert "人设" not in get("#meta").inner_text()
        expect(get("#stage .badge").first).to_have_text("以牙还牙")
        button("notes").click()
        expect(get(".note-log")).to_contain_text("测试观察员")
        button("close").click()
        button("new").click()
        expect(get("#persona-setup")).to_contain_text("原始策略")
        get("#ruleset").select_option("classic")
        button("create").click()
        expect(get("#meta")).to_contain_text("002")
        expect(get(".scene")).to_have_attribute("data-scene","lake")
        expect(get("#stage .speech")).to_have_count(0)
        assert "personas" not in json.loads(writes[-1][1])
        button("live").click()
        expect(get("#persona-setup")).to_contain_text("纯模型")
        get("#ruleset").select_option("classic")
        get("#note-new").uncheck()
        button("setup-personas").click()
        expect(left.locator("input[name=title]")).to_have_value("测试观察员")
        command("on").click()
        command("apply").click()
        expect(get("#persona-setup")).to_contain_text("测试观察员")
        assert not get("#note-new").is_checked() and get("#ruleset").input_value()=="classic"
        button("route-api").click()
        expect(get("#persona-setup")).to_contain_text("测试观察员")
        button("close").click()
        button("live").click()
        expect(get("#persona-setup")).to_contain_text("纯模型")
        button("close").click()
        offset=len(writes)
        page.goto(URL+"/?panel=gallery")
        expect(get("#wardrobe")).to_be_visible()
        cfg=page.request.get(URL+"/api/config").json()
        has_pack=cfg["arena_pack"]
        expect(get(".look-choice")).to_have_count(5 if has_pack else 2)
        expect(get('.look-choice[data-look="jade"]')).to_have_attribute("aria-pressed","true")
        shot("gallery")
        for w,h in [(320,640),(390,844),(720,720),(900,710),(1366,768)]:
            page.set_viewport_size({"width":w,"height":h})
            no_overflow("#wardrobe")
            if w==390:shot("gallery-390")
        page.set_viewport_size({"width":1440,"height":940})
        if has_pack:
            get('.look-choice[data-look="suit"]').click()
            expect(get("#wardrobe")).to_contain_text("MIT")
            expect(get("#wardrobe")).to_contain_text("小叶子XIYZ")
            shot("suit")
        else:get('.look-choice[data-look="classic"]').click()
        art("apply").click()
        expect(get("#wardrobe")).to_have_count(0)
        page.reload()
        src="astra-suit.png" if has_pack else "gpt-dragon.png"
        expect(get("#stage .mascot").first).to_have_attribute("src",__import__('re').compile(src+"$"))
        assert get("#stage .mascot").last.get_attribute("src").endswith("rice.png")
        # Every result stays in the chosen outfit and has a distinct final frame.
        page.emulate_media(reduced_motion="reduce")
        def check_changes(dragon,whale):
            button("motions").click()
            signatures=[set(),set()]
            for pose in ("A","draw","B"):
                get('[data-pose="'+pose+'"]').click()
                drawings=get("#modal .posed canvas.motion[data-frame='3']")
                expect(drawings).to_have_count(2)
                for i,wanted in enumerate((dragon,whale)):
                    canvas=drawings.nth(i)
                    assert canvas.get_attribute("data-look")==wanted
                    signatures[i].add(canvas.evaluate("""c=>{
                       const pixels=c.getContext('2d').getImageData(0,0,c.width,c.height).data;
                       let total=0;
                       for(let i=0;i<pixels.length;i+=16)total+=pixels[i]*pixels[i+3];
                       return total;
                    }"""))
                if pose=="B":shot("poses-"+dragon)
            assert all(len(items)==3 and min(items)>0 for items in signatures),signatures
            button("close").click()
        check_changes("suit" if has_pack else "classic","rice")
        # A temporary art change must not discard edits in a parent dialog.
        button("personas").click()
        left.locator("input[name=title]").fill("在编辑中的人设")
        command("look").click()
        get('.look-choice[data-look="classic"]').click()
        art("apply").click()
        expect(left.locator("input[name=title]")).to_have_value("在编辑中的人设")
        expect(left.locator("[role=switch]")).to_have_attribute("aria-checked","true")
        command("close").click()
        button("gallery").click()
        get('[data-figure="whale"]').click()
        get("#look-file").set_input_files({"name":"bad.svg","mimeType":"image/svg+xml","buffer":b"<svg onload=alert(1) />"})
        expect(get("#art-feedback")).to_contain_text("PNG")
        get("#look-file").set_input_files({"name":"bad.png","mimeType":"image/png","buffer":b"<svg onload=alert(1) />"})
        expect(get("#art-feedback")).to_contain_text("PNG")
        get("#look-file").set_input_files(str(ROOT/"static/characters/feiyu-whale.png"))
        expect(get("#wardrobe .look-choice.imported")).to_have_count(1,timeout=7000)
        art("apply").click()
        page.reload()
        expect(get("#stage .mascot").last).to_be_visible()
        assert get("#stage .mascot").last.get_attribute("src").startswith("blob:"+URL+"/")
        get(".figure").last.click()
        get('[data-pose="win"]').click()
        expect(get("#modal canvas.motion[data-frame='3'][data-look^=import-]")).to_have_count(1)
        button("close").click()
        button("gallery").click()
        get('[data-figure="whale"]').click()
        page.once("dialog",lambda d:d.accept())
        art("delete").click()
        expect(get(".look-choice.imported")).to_have_count(0)
        art("close").click()
        button("gallery").click()
        art("reset-all").click()
        expect(get("#wardrobe")).to_have_count(0)
        page.reload()
        expect(get("#stage .mascot").first).to_be_visible()
        assert get("#stage .mascot").first.get_attribute("src").endswith("jade-dragon.png")
        assert get("#stage .mascot").last.get_attribute("src").endswith("rice.png")
        check_changes("jade","rice")
        assert len(writes)==offset,writes[offset:]
        shot("arena")
        for w,h in [(320,640),(360,720),(390,844),(701,780),(768,900),(801,680),(981,725),(1100,610),(1160,768),(1260,688),(1440,900)]:
            page.set_viewport_size({"width":w,"height":h})
            no_overflow(".top")
            no_overflow("#stage")
        button("new").click()
        button("setup-personas").click()
        command("on").click()
        command("round").click()
        command("apply").click()
        button("create").click()
        expect(get("#meta")).to_contain_text("003")
        payload=json.loads(writes[-1][1])
        assert payload["persona_scope"]=="round" and payload["personas"][0]["title"]=="测试观察员"
        assert not any(t in writes[-1][1] for t in ('blob:',"image/png","receipt.png","data:image"))
        page.set_viewport_size({"width":375,"height":800})
        button("personas").click()
        get('[data-card="tab"][data-i="1"]').click()
        expect(right).to_be_visible()
        right.locator("input[name=title]").fill("蓝色访客")
        command("pure").click()
        command("apply").click()
        expect(get("#meta")).to_contain_text("原始策略")
        assert json.loads(writes[-1][1])["cards"]==[None,None]
        assert not errors,errors
        print("PASS: per-seat edit, templates, one-round effect, restore, pure defaults, independent art and private imports. Optional art pack",has_pack)
        browser.close()


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as tmp:
        env={k:v for k,v in os.environ.items() if k.upper() not in ("OPENAI_API_KEY","DEEPSEEK_API_KEY")}
        env["DRAGONLAB_DB"]=str(Path(tmp)/"cards.db")
        with subprocess.Popen([ROOT/".venv/Scripts/python.exe","-m","uvicorn","app:app","--host","127.0.0.1",
                               "--port","18739","--log-level","error"],env=env,cwd=ROOT) as server:
            try:
                opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
                for _ in range(90):
                    if server.poll() is not None:raise RuntimeError("Test fixture startup failed")
                    try:
                        with opener.open(URL+"/api/config",timeout=.5) as r:
                            if "persona_presets" in json.load(r):break
                    except OSError:pass
                    time.sleep(.1)
                else:raise RuntimeError("Test fixture not ready")
                exercise()
            finally:
                server.terminate()
                server.wait(timeout=10)
