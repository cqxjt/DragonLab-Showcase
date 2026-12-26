"""Run with system Python + Playwright: python -X utf8 tests/browser_live.py.

Exercise the real browser, app, SQLite and both provider adapters. Replace the
outbound HTTP transport *inside a temporary server*, with no production keys.
"""
import asyncio
import json
import math
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request


ROOT = Path(__file__).resolve().parents[1]
PORT = 18733
URL = f"http://127.0.0.1:{PORT}"
KEYS = {"openai": "sk-" + "0" * 32, "deepseek": "sk-" + "1" * 32}
ENDPOINTS = {
    "https://api.openai.com/v1/chat/completions": "openai",
    "https://api.deepseek.com/chat/completions": "deepseek",
}
PUBLIC = "<b>合作</b>"


def serve(directory):
    """Run only in the .venv child. Block network mistakes even if HTTP code changes."""
    def local_only(event, args):
        if event == "socket.connect" and args[1][0] not in ("127.0.0.1", "::1"):
            raise PermissionError("External network disabled in browser_live.py")
        if event == "socket.getaddrinfo" and args[0] not in ("127.0.0.1", "::1", "localhost", None):
            raise PermissionError("External DNS disabled in browser_live.py")

    sys.addaudithook(local_only)
    os.environ["DRAGONLAB_DB"] = str(directory / "test.db")
    for provider, fake in KEYS.items():
        os.environ[provider.upper() + "_API_KEY"] = fake

    import httpx
    import uvicorn

    calls = dict.fromkeys(KEYS, 0)

    async def fake_send(self, request, **kwargs):
        provider = ENDPOINTS[str(request.url)]
        assert request.method == "POST"
        assert request.headers["authorization"] == "Bearer " + KEYS[provider]
        body = json.loads(request.content)
        assert all(key not in str(body) for key in KEYS.values())
        public = json.loads(body["messages"][-1]["content"])
        assert public["you"] == ("A" if provider == "openai" else "B")
        assert len(public["actions"]) == public["round"] - 1
        assert len(public["recent"]) <= 2
        assert not ({"players", "live", "strategy", "api_cost_cny", "private"} & public.keys())
        calls[provider] += 1
        attempt = calls[provider]
        # DeepSeek's first move at round 3 fails validation. The retry must
        # reuse GPT's already accepted move and must not alter the public chat.
        if "messages" not in public:
            answer = {"message": PUBLIC if provider == "openai" else "一起合作吧！"}
        else:
            expected = [PUBLIC, "一起合作吧！"]
            if provider == "deepseek":
                expected.reverse()
            assert public["messages"] == dict(zip(("我方", "对手"), expected))
            assert "150" in body["messages"][0]["content"] and "距生存线还差" in public
            fail = provider == "deepseek" and public["round"] == 3 and attempt == 6
            answer = {"action": "invalid" if fail else "C"}
        with (directory / "calls.log").open("a", encoding="utf-8") as log:
            print(provider, file=log)
        if attempt == 1:
            # Keep both first replies in flight until the UI has sent a pause.
            deadline = time.monotonic() + 12
            while not (directory / "release").exists():
                if time.monotonic() > deadline:
                    raise TimeoutError("UI did not pause the first phase")
                await asyncio.sleep(0.02)
        await asyncio.sleep(0.04)
        return httpx.Response(200, request=request, json={
            "id": f"test-{provider}-{attempt}",
            "object": "chat.completion",
            "model": body["model"],
            "choices": [{"index": 0, "finish_reason": "stop", "message": {
                "role": "assistant", "content": json.dumps(answer, ensure_ascii=False),
            }}],
            "usage": {"prompt_tokens": 230, "completion_tokens": 20, "total_tokens": 250,
                      "prompt_cache_hit_tokens": 0, "prompt_cache_miss_tokens": 230,
                      "prompt_tokens_details": {"cached_tokens": 0}},
        })

    httpx.AsyncClient.send = fake_send
    sys.path.insert(0, str(ROOT))
    with socket.socket() as sock:
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        sock.bind(("127.0.0.1", PORT))
        server = uvicorn.Server(uvicorn.Config("app:app", log_level="error"))
        server.run(sockets=[sock])


def exercise(directory):
    from playwright.sync_api import sync_playwright, expect

    def calls():
        path = directory / "calls.log"
        return path.read_text(encoding="utf-8").splitlines() if path.exists() else []

    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", args=["--disable-background-networking"])
        page = browser.new_page(viewport={"width": 1440, "height": 900}, service_workers="block")
        page.set_default_timeout(5000)
        errors, steps = [], []
        page.on("pageerror", lambda exc: errors.append(str(exc)))

        def check_request(route):
            req = route.request
            if not req.url.startswith(URL + "/"):
                errors.append("An unexpected external browser request was blocked")
                return route.abort()
            if req.url.endswith("/step"):
                steps.append(req.post_data_json)
            route.continue_()

        page.route("**/*", check_request)

        def button(key):
            return page.locator(f'[data-do="{key}"]:visible').last

        def get_match():
            data = page.request.get(match_url).json()
            assert not any(key in str(data) for key in KEYS.values())
            return data

        page.goto(URL + "/#live")
        button("create-live").wait_for()
        assert button("create-live").is_disabled()
        button("route-api").click()
        assert button("create-live").is_enabled()
        button("close").click()
        button("new").click()
        button("mode-live").click()
        button("route-api").click()
        assert "12 次请求" in page.locator("#trial-quote").inner_text()
        page.locator("#note-new").uncheck()
        assert "8 次请求" in page.locator("#trial-quote").inner_text()
        with page.expect_response(lambda r: r.url == URL + "/api/matches" and r.request.method == "POST") as created:
            button("create-live").click()
        initial = created.value.json()
        assert initial["survival_threshold"] == 150
        match_url = URL + "/api/matches/" + str(initial["id"])
        assert initial["mode"] == "live" and not initial["rounds"] and not calls()
        assert all(key not in str(initial) for key in KEYS.values())
        assert initial["api_cost_cny"] == 0
        page.locator("dialog[open]").wait_for(state="hidden")
        page.select_option("#speed", "4")
        button("toggle").click()
        page.wait_for_function("async url => (await (await fetch(url)).json()).live.busy", arg=match_url)
        assert get_match()["live"]["budget"]["match"]["held"] > 0
        with page.expect_response(match_url + "/pause") as paused:
            button("toggle").click()
        assert paused.value.ok and "已停止推进" in page.locator("#live-status").inner_text()
        (directory / "release").touch()
        page.get_by_text("已暂停", exact=True).wait_for()
        after_pause = get_match()
        assert after_pause["pending"] and not after_pause["rounds"]
        expect(page.locator(".scene")).to_have_attribute("data-scene","lake")
        assert page.locator("#stage .speech").first.text_content() == PUBLIC
        assert page.locator("#stage .speech b").count() == 0
        assert not page.locator("#stage .motion, .verdict").count()
        assert after_pause["live"]["budget"]["match"]["held"] == 0 and len(calls()) == 2
        print("PASS: in-flight pause, reservation and settlement", flush=True)

        button("toggle").click()
        button("continue-full").wait_for(timeout=14000)
        trial = get_match()
        assert trial["record_notes"] is False
        assert trial["live"]["checkpoint"] and len(trial["rounds"]) == 2
        assert 0 < trial["api_cost_cny"] < 2
        assert len(steps) == 4 and len(calls()) == 8
        assert page.locator("#log .speaking p").first.text_content() == PUBLIC
        assert page.locator("#log .speaking p b").count() == 0
        print("PASS: trial checkpoint, escaped model text, 8 fixture calls", flush=True)

        button("continue-full").click()
        button("retry").wait_for(timeout=12000)
        failed = get_match()
        assert failed["live"]["error"] and failed["pending"] and len(failed["rounds"]) == 2
        expect(page.locator(".scene")).to_have_attribute("data-scene","lake")
        assert "第 3 轮" in page.locator("#live-status").inner_text()
        assert "C 或 D" in page.locator("#live-status").inner_text()
        assert len(failed["story"]["rounds"])==2
        assert all(p["status"] in ("pending","unrated","future") for p in failed["story"]["pending"])
        assert not page.locator("#stage .motion, .verdict").count()
        assert steps[4]["continue_full"] is True and len(steps) == 6
        assert len(calls()) == 12
        partial = page.request.get(match_url + "/export").json()
        assert [r["actions"] for r in partial["rounds"]] == [r["actions"] for r in trial["rounds"]]
        assert "requests" not in partial and "pending" not in partial
        assert not any(key in str(partial) for key in KEYS.values())
        page.reload()
        button("retry").wait_for()
        assert len(calls()) == 12
        page.select_option("#speed", "4")
        button("retry").click()
        page.locator("#timeline button:nth-child(3):enabled").wait_for()
        assert len(calls()) == 13 and len(steps) == 7
        button("toggle").click()
        page.locator(".winner").wait_for(timeout=55000)
        assert steps[6]["retry"] is True
        assert calls().count("openai") == 40 and calls().count("deepseek") == 41
        final = get_match()
        assert len(final["rounds"]) == 20 and final["rounds"][-1]["balance"] == [300, 300]
        assert final["winner"] == "draw" and not final["live"]["error"]
        expect(page.locator(".scene")).to_have_attribute("data-scene","settlement")
        assert page.locator(".verdict").all_inner_texts() == ["全场平局", "全场平局"]
        page.locator("#stage .posed canvas.motion").last.wait_for()
        assert final["api_cost_cny"] > trial["api_cost_cny"]
        assert final["live"]["budget"]["match"]["held"] == 0
        assert len(final["live"]["usage"]) == 2
        assert sum(row["calls"] for row in final["live"]["usage"]) == 81
        for row in final["live"]["usage"]:
            assert row["cost_cny"] > 0
            assert row["input_tokens"] == row["calls"] * 230
            assert row["output_tokens"] == row["calls"] * 20
        print("PASS: resume after explicit retry, 81 fixture calls, 20 rounds", flush=True)

        button("cost").click()
        panel = page.locator("dialog[open]")
        panel.wait_for()
        assert "GPT" in panel.inner_text() and "DeepSeek" in panel.inner_text()
        button("close").click()
        with page.expect_download() as download:
            button("export").click()
        record = json.loads(Path(download.value.path()).read_text(encoding="utf-8"))
        assert "live" not in record and "requests" not in record and "api_cost_cny" not in record
        assert [r["balance"] for r in record["rounds"]] == [r["balance"] for r in final["rounds"]]
        button("history").click()
        page.once("dialog",lambda dialog: dialog.accept())
        with page.expect_download() as archive:
            button("archive").click()
        record = json.loads(Path(archive.value.path()).read_text(encoding="utf-8"))
        button("close").click()
        assert set(record["live"]["budget"]) == {"match"}
        assert record["mode"] == "live" and record["rounds"] == final["rounds"]
        assert record["api_cost_cny"] == final["api_cost_cny"]
        assert len(record["requests"]) == 81
        assert all(row["returned_model"] and row["cost_cny"] > 0 for row in record["requests"])
        assert math.isclose(sum(row["cost_cny"] for row in record["requests"]), record["api_cost_cny"])
        assert {"manual_pause", "trial_pause", "continue_full", "system_pause", "manual_retry"} <= {
            event["kind"] for event in record["interventions"]
        }
        assert all(key not in str(record) for key in KEYS.values())
        requests_before_replay = len(steps)
        button("replay").click()
        page.get_by_text("回放中", exact=True).wait_for()
        button("toggle").click()
        page.locator("#timeline button").nth(2).click()
        assert page.locator(".score").first.inner_text().startswith("130")
        assert get_match()["revision"] == final["revision"]
        assert len(calls()) == 81 and len(steps) == requests_before_replay
        assert not errors, errors
        print("PASS: usage, JSON export, read-only replay and local browser requests")
        browser.close()


def main():
    with tempfile.TemporaryDirectory() as tmp:
        env = {k: v for k, v in os.environ.items() if k.upper() not in ("OPENAI_API_KEY", "DEEPSEEK_API_KEY")}
        cmd = [ROOT / ".venv/Scripts/python.exe", "-X", "utf8", Path(__file__), "--fixture", tmp]
        with subprocess.Popen(cmd, cwd=ROOT, env=env) as server:
            try:
                direct = urllib.request.build_opener(urllib.request.ProxyHandler({}))
                for _ in range(60):
                    if server.poll() is not None:
                        raise RuntimeError("Test server exited before startup")
                    try:
                        with direct.open(URL + "/api/config", timeout=0.4) as response:
                            config = json.load(response)
                        if (Path(tmp) / "test.db").exists():
                            assert config["beta"]["ready"]
                            assert all(key not in str(config) for key in KEYS.values())
                            break
                    except OSError:
                        pass
                    time.sleep(0.1)
                else:
                    raise RuntimeError("Isolated server did not start")
                assert server.poll() is None
                exercise(Path(tmp))
            finally:
                server.terminate()


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--fixture":
        serve(Path(sys.argv[2]))
    else:
        main()
