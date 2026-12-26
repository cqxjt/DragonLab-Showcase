"""Sign-in through Chrome with an intercepted authorize URL and signed local fixtures.

The only listeners are temporary loopback servers. No personal account, keys,
browser profile or production credential store are used.
"""
import asyncio
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import urllib.request
from urllib.parse import parse_qs, urlencode, urlsplit

ROOT = Path(__file__).resolve().parents[1]
PORT = 18736
URL = f"http://127.0.0.1:{PORT}"
CLIENT = "oaiapp_fixture_209283"


def serve(tmp):
    def forbid_external(event, args):
        if event == "socket.connect" and args[1][0] not in ("127.0.0.1", "::1"):
            raise PermissionError
        if event == "socket.getaddrinfo" and args[0] not in ("127.0.0.1","localhost","::1",None):
            raise PermissionError
    sys.addaudithook(forbid_external)
    sys.path.insert(0, str(ROOT))
    os.environ["DRAGONLAB_DB"] = str(tmp/"test.db")
    import uvicorn
    import httpx
    import credentials
    import subscription
    import test_access as fixtures
    import app
    import launch

    def prompt(provider):
        assert provider=="deepseek"
        credentials.vault.put_key("deepseek",fixtures.DEEP,True)
        return True

    def post(url, **kwargs):
        if url == subscription.REVOKE:
            return httpx.Response(200)
        assert url == subscription.TOKEN
        assert kwargs["data"]["client_id"] == CLIENT
        return httpx.Response(200,json=fixtures.grant(subscription._pending))

    async def hold_until(name):
        deadline = time.monotonic()+25
        while not (tmp/name).exists():
            if time.monotonic()>deadline:
                raise TimeoutError("The observer never saw the fixture")
            await asyncio.sleep(.02)

    async def send(client,request,**kwargs):
        target = str(request.url)
        data = json.loads(request.content)
        left=dict(observation="对手提出共同获利，本轮没有违约记录。",risk="承诺不具约束力，单方背叛会拉大差距。",
                  priority="先观察对方能否兑现承诺，争取稳定收益。")
        right=dict(observation="GPT 本轮提议携手获胜。",risk="两人若都防守，会各损失五枚金币。",
                   priority="保持互信，避免在谈判初期陷入相互背叛。")
        if target == subscription.RESOURCE+"/responses":
            assert request.headers["authorization"] == "Bearer "+fixtures.ACCESS
            instructions=data["instructions"]
            if "observation" in instructions:
                return fixtures.stream(fixtures.event("note",left))
            if "action" in instructions:
                assert json.loads(data["input"][0]["content"])["your_note"]==left
            return fixtures.stream(fixtures.event("act" if "action" in instructions else "talk"))
        assert target=="https://api.deepseek.com/chat/completions"
        assert request.headers["authorization"] == "Bearer "+fixtures.DEEP
        instructions=data["messages"][0]["content"]
        if "observation" in instructions:
            await hold_until("second-note")
        if "action" in instructions:
            assert json.loads(data["messages"][1]["content"])["your_note"]==right
            await hold_until("second-action")
        content = right if "observation" in instructions else (
            {"message":"同意合作"} if "message" in instructions else {"action":"C"})
        return httpx.Response(200,json={
            "model":"ds","usage":{"prompt_tokens":302,"completion_tokens":10},
            "choices":[{"finish_reason":"stop","message":{"content":json.dumps(content)}}]})

    credentials.prompt_key = prompt
    launch.open_private = lambda port: port == PORT
    httpx.get = fixtures.get
    httpx.post = post
    httpx.AsyncClient.send = send
    uvicorn.run(app.app,host="127.0.0.1",port=PORT,access_log=False,log_level="error")


def exercise(tmp):
    from playwright.sync_api import sync_playwright, expect
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True)
        page = browser.new_page(viewport={"width":1366,"height":840},service_workers="block")
        page.set_default_timeout(6000)
        errors, writes, logins = [], [], []
        page.on("pageerror",lambda exc:errors.append(str(exc)))
        page.on("dialog",lambda d:d.accept())
        def route(r):
            req = r.request
            if req.url.startswith("https://auth.openai.com/api/accounts/authorize?"):
                params = {k:v[0] for k,v in parse_qs(urlsplit(req.url).query).items()}
                assert params["client_id"]=="dynamic_agent_client"
                assert "chatgpt.tokens.use.direct" in params["scope"]
                assert params["redirect_uri"].startswith("http://127.0.0.1:")
                logins.append(True)
                target=params["redirect_uri"]+"?"+urlencode(dict(state=params["state"],client_id=CLIENT,code="fixture"))
                return r.fulfill(status=302,headers={"Location":target})
            if req.url.startswith("http://127.0.0.1:"):
                if req.method=="POST":
                    writes.append((req.url,req.post_data))
                return r.continue_()
            errors.append("Unexpected external request")
            r.abort()
        page.route("**/*",route)
        def button(k):
            return page.locator(f'button[data-do="{k}"]:visible').last
        def fits():
            return page.evaluate("""() => document.documentElement.scrollWidth<=innerWidth+1 &&
                [...document.querySelectorAll('dialog[open],header nav')].every(el=>el.scrollWidth<=el.clientWidth+1)""")
        def screenshot(name):
            if "--review" in sys.argv or ("--watch-review" in sys.argv and name.startswith("watch-")):
                page.screenshot(path=str(ROOT/"data"/name),animations="disabled")

        page.goto(URL)
        button("access").click()
        button("login").wait_for()
        button("private").click()
        expect(page.locator("dialog")).to_contain_text("已打开独立窗口")
        button("close").click()
        page.goto(URL+"/?panel=access&private=1")
        expect(page.locator("dialog")).to_contain_text("请从这里重新登录")
        assert not button("private").count()
        button("close").click()
        page.goto(URL+"/")
        button("access").wait_for()
        page.evaluate("location.hash='access'")
        button("login").wait_for()
        page.evaluate("Promise.all([...document.images].map(i=>i.decode()))")
        screenshot("access-desktop.png")
        if "--review" in sys.argv:
            page.locator("dialog").screenshot(path=str(ROOT/"data"/"access-preview.png"),animations="disabled")
        assert not page.locator("dialog input").count()
        for w,h in [(1440,900),(1024,768),(981,625),(870,620),(710,640),(390,844),(360,705),(320,640)]:
            page.set_viewport_size({"width":w,"height":h})
            assert fits(),(w,"initial")
            if w==390:
                screenshot("access-mobile.png")
        page.set_viewport_size({"width":1366,"height":840})
        button("key-add").click()
        expect(button("key-remove")).to_be_visible()
        assert any(path.endswith("/access/key/prompt") and json.loads(s)=={"provider":"deepseek"} for path,s in writes)
        button("login").click()
        page.locator("#plan-model").wait_for(timeout=15000)
        assert logins==[True]
        expect(page.locator("dialog")).to_contain_text("已连接")
        assert "fixture-code" not in page.url
        page.wait_for_function("() => !location.hash")
        button("plan-refresh").click()
        expect(page.locator("dialog")).to_contain_text("已刷新")
        screenshot("access-connected.png")
        page.reload()
        button("access").click()
        page.locator("#plan-model").wait_for()
        assert "将消耗" not in page.locator("dialog").inner_text()
        button("live").click()
        button("create-live").wait_for()
        assert button("create-live").is_enabled()
        assert button("route-plan").get_attribute("aria-pressed")=="true"
        assert page.locator("#ruleset").input_value()=="survival"
        assert page.locator("#note-new").is_checked()
        assert "12 次请求" in page.locator("#trial-quote").inner_text()
        screenshot("access-match.png")
        screenshot("watch-setup.png")
        for w,h in [(390,844),(320,640),(981,625),(1366,768),(1440,900)]:
            page.set_viewport_size({"width":w,"height":h})
            assert fits(),(w,"match")
            assert button("create-live").evaluate("""b=>{
                const box=b.getBoundingClientRect();
                return box.bottom<=b.closest('dialog').getBoundingClientRect().bottom+1;
            }"""), (w,"create button clipped")
        button("create-live").click()
        page.locator('dialog[open]').wait_for(state="hidden")
        expect(button("toggle")).to_contain_text("试跑")
        expect(page.locator("#watch")).to_be_visible()
        expect(button("watch")).to_have_attribute("aria-pressed","true")
        page.select_option("#speed","4")
        page.set_viewport_size({"width":1366,"height":768})
        button("toggle").click()
        # GPT arrives first. Do not release the other brief until GPT is readable.
        expect(page.locator("#watch .watch-brief")).to_contain_text("对手提出共同获利")
        expect(page.locator(".watch-head")).to_contain_text("1/2")
        expect(page.locator(".scene")).to_have_attribute("data-scene","lake")
        assert "对手提出共同获利" not in page.locator("#stage").text_content()
        button("analysis").click()
        expect(page.locator("#analysis")).to_be_visible()
        expect(page.locator("#chart-cursor")).to_have_attribute("max","0")
        assert page.locator(".pledge-row").count()==2
        assert page.locator(".metric-score").all_inner_texts()==["100","100"]
        assert not page.locator(".pledge-row .broken,.pledge-row .kept").count()
        button("return-arena").click()
        assert "GPT 本轮提议" not in page.locator("#watch").inner_text()
        assert not page.locator(".verdict").count()
        assert sum(path.endswith("/step") for path,body in writes)==2
        screenshot("watch-first.png")
        button("log").click()
        expect(page.locator("#log")).to_contain_text("同意合作")
        button("watch").click()
        expect(page.locator("#watch .watch-brief")).to_contain_text("对手提出共同获利")
        assert not any(path.endswith("/pause") for path,body in writes)
        (tmp/"second-note").touch()
        expect(page.locator("#watch")).to_contain_text("GPT 本轮提议")
        expect(page.locator(".watch-head")).to_contain_text("等待行动揭晓")
        expect(page.locator("#live-status")).to_contain_text("提交秘密行动")
        expect(page.locator(".scene")).to_have_attribute("data-scene","lake")
        assert "GPT 本轮提议" not in page.locator("#stage").text_content()
        assert not page.locator("#event-cue").count()
        assert not page.locator(".verdict").count()
        assert "private" not in page.locator("#watch").inner_text()
        assert sum(path.endswith("/step") for path,body in writes)==3
        for w,h in [(1366,768),(1024,768),(390,844),(320,640),(1440,900)]:
            page.set_viewport_size({"width":w,"height":h})
            assert fits() and page.locator("#watch").evaluate("e=>e.scrollWidth<=e.clientWidth+1")
            assert page.locator(".asidehead").evaluate("e=>e.scrollWidth<=e.clientWidth+1")
            assert page.locator(".asidehead [data-do=export] svg").is_visible()
            if w==390:
                page.locator("aside").scroll_into_view_if_needed()
            screenshot(f"watch-both-{w}.png")
        (tmp/"second-action").touch()
        button("continue-full").wait_for(timeout=15000)
        expect(page.locator(".scene")).to_have_attribute("data-scene","settlement")
        assert not any(path.endswith("/pause") for path,body in writes)
        print("PASS: per-side live briefs before action reveal, view switch without pause, mobile fit",flush=True)
        expect(page.locator("dialog")).to_contain_text("人民币金额仅计肥鱼")
        screenshot("access-bill.png")
        assert sum(path.endswith('/step') for path,s in writes)==6
        button("notes").click()
        expect(page.locator(".note-grid")).to_contain_text("对手提出共同获利")
        expect(page.locator(".note-grid")).to_contain_text("GPT 本轮提议")
        assert page.locator(".note-card").count()==2
        assert page.locator("#journal-round").input_value()=="2"
        screenshot("notes-preview.png")
        if "--review" in sys.argv:
            page.locator("dialog").screenshot(path=str(ROOT/"data"/"journal-example.png"),animations="disabled")
        page.keyboard.press("ArrowLeft")
        expect(page.locator("#journal-round")).to_have_value("1")
        for w,h in [(390,844),(320,640),(1366,840)]:
            page.set_viewport_size({"width":w,"height":h})
            assert fits(), (w,"journal")
        button("close").click()
        page.locator(".journal-entry").click()
        expect(page.locator("#journal-round")).to_have_value("2")
        button("close").click()
        with page.expect_download() as dl:
            button("export").click()
        record=json.loads(Path(dl.value.path()).read_text(encoding="utf-8"))
        assert "requests" not in record and "decision_notes" not in record["rounds"][0]
        assert "live" not in record and "persona_log" not in record
        button("history").click()
        with page.expect_download() as archive:
            button("archive").click()
        record=json.loads(Path(archive.value.path()).read_text(encoding="utf-8"))
        button("close").click()
        assert len(record["requests"])==12
        assert record["survival_threshold"]==150
        assert len(record["rounds"][0]["decision_notes"])==2
        assert all("private" not in str(r) for r in record["rounds"])
        assert sum(path.endswith('/step') for path,s in writes)==6
        assert all('"gpt_access":"subscription"' in body for path,body in writes if path.endswith("/matches"))
        text=page.content()+str(writes)+str(page.evaluate("JSON.stringify([localStorage,sessionStorage])"))
        assert not any(part in text for part in ("fixture_only_","sk-deepseek-unit",CLIENT))
        # Replaying just the first round must not show future decision notes.
        page.locator("#timeline button").first.click()
        expect(page.locator("#watch")).to_be_hidden()
        page.locator(".journal-entry").click()
        expect(page.locator("#journal-round")).to_have_value("1")
        assert page.locator("#journal-round option").count()==1
        assert not page.locator(".journal-setting").count()
        button("close").click()
        button("replay").click()
        page.locator(".journal-entry").click()
        button("journal-set").click()
        expect(page.locator(".journal-setting")).to_contain_text("未开启")
        assert page.locator(".note-card").count()==2
        assert sum(path.endswith('/step') for path,s in writes)==6
        button("cost").click()
        page.locator("#note-gate").wait_for()
        assert not page.locator("#note-gate").is_checked()
        page.locator("#note-gate").check()
        with page.expect_request(lambda req: req.url.endswith("/step")) as step:
            button("continue-full").click()
        assert step.value.post_data_json["record_notes"] is True
        button("toggle").click()
        expect(button("toggle")).to_have_text("继续决策")
        page.locator(".journal-entry").click()
        expect(page.locator(".note-locked")).to_contain_text("实时思考")
        assert not page.locator(".note-card").count()
        button("watch").click()
        expect(page.locator("#watch")).to_be_visible()
        assert not page.locator(".watch-brief").count()
        button("access").click()
        button("account-logout").click()
        # Account selection also has data-do=login while a logout is still pending.
        page.locator(".chat-login").wait_for()
        expect(page.locator("dialog")).to_contain_text("已退出")
        button("key-remove").click()
        expect(page.locator("dialog")).to_contain_text("已从龙巢移除")
        assert not errors, errors
        print("PASS: sign-in, DPAPI, account models, no key in HTTP/HTML/storage, mixed trial, billing, logout, key removal")
        browser.close()


if __name__=="__main__":
    if "--serve" in sys.argv:
        serve(Path(sys.argv[-1]))
    else:
        with tempfile.TemporaryDirectory() as d:
            env = {k:v for k,v in os.environ.items() if k.upper() not in ("OPENAI_API_KEY","DEEPSEEK_API_KEY")}
            cmd=[ROOT/".venv/Scripts/python.exe","-X","utf8",Path(__file__),"--serve",d]
            with subprocess.Popen(cmd,cwd=ROOT,env=env) as server:
                try:
                    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
                    for _ in range(100):
                        if server.poll() is not None:
                            raise RuntimeError("Fixture could not start")
                        try:
                            with opener.open(URL+"/api/config",timeout=0.4) as res:
                                assert not json.load(res)["beta"]["ready"]
                            if (Path(d)/"test.db").exists():
                                break
                        except OSError:
                            pass
                        time.sleep(.1)
                    else:
                        raise RuntimeError("Fixture not listening")
                    exercise(Path(d))
                finally:
                    server.terminate()
                    server.wait(timeout=8)
