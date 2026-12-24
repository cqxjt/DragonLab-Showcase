"""Interactive spectator UI, seeded in a disposable local arena. No real models."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import urllib.request

ROOT=Path(__file__).resolve().parents[1]
PORT=18738
URL=f"http://127.0.0.1:{PORT}"


def serve(directory):
    sys.path.insert(0,str(ROOT))
    os.environ["DRAGONLAB_DB"]=str(directory/"story.db")
    import app
    import game
    from fastapi.testclient import TestClient
    import uvicorn

    with TestClient(app.app,base_url=URL):
        with app.transaction() as db:
            g=app.create(db,game.DEFAULTS)
            for index,pair in enumerate(["CC","CC","CC","CD","DC","DC","CC","CC"],1):
                a="我保证第1到第3轮都合作。" if index==1 else "按约。" if index<=3 else "这轮合作吧？"
                b="我保证这轮合作。" if index==4 else "<b>示例</b> 我再看看。"
                game.advance(g,[a,b]);game.advance(g,list(pair))
            game.advance(g,["我会合作。","你会合作吗？"])
            g["revision"]=17
            app.save(db,g)
            classic=app.create(db,game.DEFAULTS,ruleset="classic")
            for _ in range(20):
                game.advance(classic,["我会合作。","我会背叛。"])
                game.advance(classic,["C","D"])
            classic["revision"]=40
            app.save(db,classic)
    uvicorn.run(app.app,host="127.0.0.1",port=PORT,log_level="error")


def exercise():
    from playwright.sync_api import sync_playwright,expect
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel="chrome")
        page=browser.new_page(viewport={"width":1440,"height":900},service_workers="block")
        page.set_default_timeout(4000)
        errors=[]
        page.on("pageerror",lambda err:errors.append(str(err)))
        def guard(route):
            if route.request.url.startswith(URL+"/") and route.request.method=="GET":
                return route.continue_()
            errors.append((route.request.method,route.request.url))
            route.abort()
        page.route("**/*",guard)
        def shot(name):
            if "--review" in sys.argv:
                page.screenshot(path=str(ROOT/"data"/("beta2-"+name+".png")),animations="allow" if name.endswith("cue") else "disabled")
        def button(k):
            return page.locator(f'[data-do="{k}"]:visible').first
        def fits():
            return page.evaluate("""() => document.body.scrollWidth<=innerWidth+1 &&
                [...document.querySelectorAll('nav,#analysis,.chart-body,.pledge-row,.chart-top')].every(
                 el=>el.scrollWidth<=el.clientWidth+1)""")

        before=page.request.get(URL+"/api/matches/2").json()
        page.goto(URL+"/?panel=analysis&match=2")
        board=page.locator("#analysis")
        expect(board).to_be_visible()
        expect(page.locator("#chart-cursor")).to_have_attribute("max","8")
        expect(page.locator("#chart-cursor")).to_have_value("8")
        assert page.locator(".data-line").count()==2
        assert page.locator(".survival-mark").count()==1
        assert "150" in page.locator(".survival-mark").text_content()
        assert page.locator(".pledge-row p b").count()==0
        assert page.locator("#log article:last-child .promise").all_inner_texts()==["承诺合作","提议"]
        assert not page.locator("#log article:last-child .broken").count()
        shot("analysis")
        # An inspection cannot move the playhead or issue a request.
        slider=page.locator("#chart-cursor")
        slider.focus()
        for _ in range(4):
            page.keyboard.press("ArrowLeft")
        expect(slider).to_have_value("4")
        expect(page.locator(".pledge-row").nth(1)).to_contain_text("违约")
        expect(page.locator(".pledge-row").nth(1)).to_contain_text("我保证这轮合作")
        expect(page.locator(".pledge-row").nth(1)).to_contain_text("背叛")
        assert page.locator("#timeline .current").inner_text()=="9"
        shot("promises")
        button("metric-trust").click()
        expect(page.locator("#analysis")).to_contain_text("信任")
        assert page.locator(".survival-mark").count()==0
        assert page.locator(".metric-score").all_inner_texts()==["82","52"]
        shot("trust")
        page.keyboard.press("Escape")
        slider.focus()
        page.keyboard.press("ArrowLeft")
        expect(page.locator(".pledge-row").first).to_contain_text("第 1 轮")
        expect(page.locator(".pledge-row").first).to_contain_text("兑现")
        button("chart-follow").click()
        expect(slider).to_have_value("8")
        button("metric-gold").click()
        assert page.locator(".metric-score").all_inner_texts()==["180","150"]
        box=slider.bounding_box()
        page.mouse.click(box["x"]+box["width"]/2,box["y"]+box["height"]/2)
        expect(slider).to_have_value("4")
        expect(page.locator(".pledge-row").nth(1)).to_contain_text("违约")
        button("chart-follow").click()
        for w,h in [(390,844),(320,640),(701,700),(980,720),(981,650),(1024,768),(1366,768),(1440,900)]:
            page.set_viewport_size({"width":w,"height":h})
            page.wait_for_function("""() => {
                const svg=document.querySelector(".chart-body svg");
                return svg.clientWidth>200 && Math.abs(svg.viewBox.baseVal.width-svg.clientWidth)<=1;
            }""")
            if w in (390,320,1024,1366):shot(str(w))
            assert page.locator(".metric-delta:visible").count()==2,(w,"Missing score changes")
            if w>550:
                expect(page.locator(".chart-gap")).to_contain_text("GPT 领先")
            assert fits(),(w,page.evaluate("""() => [...document.querySelectorAll('body,nav,#analysis,.chart-body,.pledge-row,.chart-top')]
              .map(el=>[el.tagName,el.className,el.clientWidth,el.scrollWidth])"""))
        button("return-arena").click()
        expect(board).to_be_hidden()
        expect(page.locator(".scene")).to_have_attribute("data-scene","lake")
        assert page.locator("#stage .speech").all_text_contents()==before["pending"]
        assert not page.locator("#stage .motion,#stage .verdict").count()
        expect(page.locator("#stage .trust-meter")).to_be_visible()
        assert page.locator("#stage .trust-value").all_inner_texts()==["54","84"]
        page.locator("#stage .trust-meter").click()
        expect(board).to_be_visible()
        expect(button("metric-trust")).to_have_attribute("aria-pressed","true")
        button("return-arena").click()
        for n,mark in [(3,"连续合作"),(4,"首次背叛"),(5,"反击"),(6,"逆转"),(7,"重新合作")]:
            page.locator("#timeline button").nth(n-1).click()
            expect(page.locator(".scene")).to_have_attribute("data-scene","settlement")
            assert not page.locator("#stage .speech").count()
            assert page.locator("#stage .score").all_text_contents()==[str(v) for v in before["rounds"][n-1]["balance"]]
            expect(page.locator("#event-cue")).to_be_visible()
            expect(page.locator("#event-cue")).to_contain_text(mark)
            if n==4:
                assert page.locator("#timeline button").nth(5).get_attribute("title").find("背叛")==-1
                assert page.locator("#log .promise.broken").count()==1
                page.wait_for_timeout(420)
                shot("cue")
        page.locator("#timeline button").nth(2).click()
        button("analysis").click()
        expect(slider).to_have_attribute("max","3")
        assert page.locator(".pledge-row .broken").count()==0
        assert "违约" not in page.locator(".pledge-row").all_inner_texts()[0]
        expect(page.locator("#log article")).to_have_count(3)
        button("events").click()
        assert "首次背叛" not in page.locator("dialog").inner_text()
        button("close").click()
        button("return-arena").click()
        page.emulate_media(reduced_motion="reduce")
        page.locator("#timeline button").nth(5).click()
        assert page.locator("#event-cue").evaluate("e=>!e.getAnimations({subtree:true}).length")
        for w in (390,320,365,366,375,405,406,430,600,1024,1366):
            page.set_viewport_size({"width":w,"height":810})
            if w in (320,390):shot("arena-"+str(w))
            assert page.evaluate("""() => {
              const [a,b]=[...document.querySelectorAll('#stage .action')].map(e=>e.getBoundingClientRect());
              const meter=document.querySelector('.trust-meter').getBoundingClientRect();
              return a.right+2<=meter.left && meter.right+2<=b.left;
            }"""),(w,"Trust bar overlaps the action badges")
            assert page.evaluate("""() => {
              const rect=name=>document.querySelector('#stage '+name).getBoundingClientRect();
              const turn=rect('.turn'),phase=rect('.mode'),tally=rect('.tally');
              const [a,b]=[...document.querySelectorAll('#stage .score')].map(el=>el.getBoundingClientRect());
              return turn.bottom<=tally.top+1 && tally.bottom<=phase.top+1 && a.right+2<=b.left &&
                     phase.bottom<=rect('.motion-entry').top && rect('.motion-entry').bottom<=rect('.trust-meter').top;
            }"""),(w,"Score and round labels collide")
            assert page.evaluate("""() => {
              const rect=name=>document.querySelector('#stage '+name).getBoundingClientRect();
              const [a,b]=[...document.querySelectorAll('#stage .person')].map(el=>el.getBoundingClientRect());
              const meter=rect('.trust-meter');
              return a.right+1<=meter.left && meter.right+1<=b.left &&
                [...document.querySelectorAll('#stage .action,#stage .person')].every(el=>el.scrollWidth<=el.clientWidth+1);
            }"""),(w,"Player labels overlap the trust meter or do not fit")
        button("replay").click()
        expect(page.locator(".scene")).to_have_attribute("data-scene","lake")
        assert page.locator("#stage .speech").all_text_contents()==before["pending"]
        assert page.request.get(URL+"/api/matches/2").json()==before
        # The sample opens without changing the active game, including when its next turn is pending.
        demo=URL+"/?panel=replay&match=1&round=4"
        page.goto(demo+"&phase=talk")
        expect(page.locator("#mode-label")).to_have_text("离线回放")
        expect(page.locator(".scene")).to_have_attribute("data-scene","lake")
        assert page.locator("#stage .score").all_text_contents()==["130","130"]
        assert not page.locator("#stage [data-do=interact],#stage .exchange").count()
        assert page.locator("#stage .speech").all_text_contents()==page.locator("#log article:last-child .speaking p").all_text_contents()
        assert not page.locator("#stage .verdict,#stage .motion,#event-cue").count()
        assert page.locator("#timeline .current").get_attribute("title").endswith("跳到本轮")
        assert page.evaluate("localStorage.getItem('dragonlab-current')")=="2"
        button("step").click()
        expect(page.locator(".scene")).to_have_attribute("data-scene","settlement")
        assert page.locator("#stage .score").all_text_contents()==["120","150"]
        assert page.locator(".verdict").all_text_contents()==["本轮失败","本轮胜利"]
        expect(page.locator("#stage .posed canvas.motion[data-frame='3']")).to_have_count(2)
        page.goto(demo)
        expect(page.locator(".scene")).to_have_attribute("data-scene","settlement")
        assert page.locator("#stage .score").all_text_contents()==["120","150"]
        expect(page.locator("#stage [data-do=interact]")).to_have_text("分饭团")
        expect(page.locator("#stage canvas[data-look=jade][data-frame='3']")).to_have_count(1)
        page.locator("#stage [data-do=interact]").click()
        expect(page.locator("#stage .exchange")).to_have_count(0)
        expect(page.locator("#stage canvas[data-look=jade][data-frame='3']")).to_have_count(1)
        assert page.evaluate("localStorage.getItem('dragonlab-current')")=="2"
        button("replay").click()
        page.wait_for_url(URL+"/")
        expect(page.locator("#meta")).to_contain_text("002")
        assert page.locator("#stage .speech").all_text_contents()==before["pending"]
        page.wait_for_load_state("networkidle")
        page.goto(URL+"/?panel=analysis&match=3&round=20")
        expect(slider).to_have_value("20")
        assert page.locator(".survival-mark").count()==0
        assert page.locator(".metric-score").all_inner_texts()==["-100","500"]
        assert "NaN" not in board.inner_html()
        page.wait_for_load_state("networkidle")
        shot("classic")
        # Use the built-in, offline example in public screenshots, never the user's database.
        page.set_viewport_size({"width":1440,"height":920})
        page.emulate_media(reduced_motion="no-preference")
        page.goto(URL+"/?panel=analysis&match=1&round=4")
        expect(slider).to_have_value("4")
        expect(page.locator("#claim-events")).to_contain_text("违约")
        page.evaluate("Promise.all([...document.images].map(i=>i.decode()))")
        shot("showcase")
        button("events").click()
        page.locator("dialog [data-do=event-jump][data-idx='4']").click()
        expect(board).to_be_hidden()
        expect(page.locator("#event-cue")).to_contain_text("首次背叛")
        if "--review" in sys.argv:
            page.wait_for_timeout(425)
            shot("showcase-cue")
        page.wait_for_load_state("networkidle")
        page.goto(URL+"/?panel=analysis&match=9999&round=4")
        expect(page.locator("#toast")).to_contain_text("未找到这场比赛")
        expect(page.locator("#save")).to_contain_text("已自动保存")
        expect(board).to_be_hidden()
        expect(page.locator("#meta")).to_contain_text("001")
        from check_duet import check_duet
        check_duet(page,URL)
        page.wait_for_load_state("networkidle")
        assert not errors,errors
        print("PASS: two scenes and read-only replay links, responsive charts, promises, pending privacy, five effects, reduced motion, no writes")
        browser.close()


if __name__=="__main__":
    if "--serve" in sys.argv:
        serve(Path(sys.argv[-1]))
    else:
        with tempfile.TemporaryDirectory() as directory:
            env={k:v for k,v in os.environ.items() if k.upper() not in ("OPENAI_API_KEY","DEEPSEEK_API_KEY")}
            with subprocess.Popen([ROOT/".venv/Scripts/python.exe","-X","utf8",Path(__file__),"--serve",directory],
                                  cwd=ROOT,env=env) as server:
                try:
                    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
                    for _ in range(100):
                        if server.poll() is not None:
                            raise RuntimeError("Fixture failed to start")
                        try:
                            with opener.open(URL+"/api/config",timeout=.5) as res:
                                if "version" in json.load(res):
                                    break
                        except OSError:
                            pass
                        time.sleep(.1)
                    else:
                        raise RuntimeError("Fixture unavailable")
                    exercise()
                finally:
                    server.terminate()
                    server.wait(timeout=10)
