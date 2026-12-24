"""Measure the offline duet in Chrome with a temporary database and GET-only requests."""
import argparse
import json
import os
import socket
import struct
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SIZES = [(1440, 900, 1), (1920, 1080, 1), (390, 844, 2)]
SAMPLE = """async () => {
  const before = performance.now(), durations = [], sheets = new Set(), cels = new Set();
  await new Promise(done => {
    let prev;
    function loop(t) {
      if (prev != null) durations.push(t - prev);
      prev = t;
      for (const actor of document.querySelectorAll('dialog[open] .duet canvas.motion[data-sheet]')) {
        sheets.add(actor.dataset.sheet);
        cels.add(actor.dataset.sheet + actor.dataset.frame);
      }
      if (t - before < 11000) requestAnimationFrame(loop);
      else done();
    }
    requestAnimationFrame(loop);
  });
  const sorted = durations.slice().sort((a,b) => a-b);
  const quantile = p => +sorted[Math.floor((sorted.length-1) * p)].toFixed(1);
  const gl = document.createElement('canvas').getContext('webgl2');
  const ext = gl?.getExtension('WEBGL_debug_renderer_info');
  const files = performance.getEntriesByType('resource').filter(
    r => new URL(r.name).pathname.includes('/characters/motions/')
  );
  return {
    viewport: [innerWidth, innerHeight, devicePixelRatio], raf: durations.length,
    meanHz: +(1000 * durations.length / durations.reduce((a,b) => a+b, 0)).toFixed(1),
    p50ms: quantile(.5), p95ms: quantile(.95),
    over25ms: durations.filter(t => t > 25).length, over50ms: durations.filter(t => t > 50).length,
    motionFiles: files.length, motionBytes: files.reduce((a, r) => a + r.encodedBodySize, 0),
    seenSheets: sheets.size, seenCels: cels.size,
    renderer: ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : Boolean(gl),
    firstMotionMs: +before.toFixed(1)
  };
}"""


def pixels(path):
    with path.open("rb") as fh:
        width, height = struct.unpack(">II", fh.read(24)[16:])
        return width * height


def wait_for_offline_server(child, url):
    local = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for _ in range(60):
        if child.poll() is not None:
            raise RuntimeError("Test server stopped during startup")
        try:
            with local.open(url + "/api/config", timeout=.3) as response:
                if json.load(response)["beta"]["ready"] is not False:
                    raise RuntimeError("Expected an offline fixture")
                return
        except OSError:
            time.sleep(.15)
    raise RuntimeError("Test server not ready")


def measure(browser, url, width, height, scale):
    page = browser.new_page(viewport={"width": width, "height": height},
                            device_scale_factor=scale, service_workers="block")
    blocked = []

    def guard(route):
        request = route.request
        if request.url.startswith(url + "/") and request.method == "GET":
            return route.continue_()
        blocked.append(request.method)
        route.abort()

    try:
        page.route("**/*", guard)
        page.set_default_timeout(8000)
        page.goto(url + "/?panel=motions&duet=1")
        page.locator("dialog[open] .duet canvas.motion[data-frame]").first.wait_for()
        data = page.evaluate(SAMPLE)
        if blocked or data["seenCels"] < 6:
            raise RuntimeError("Unexpected request or missing motion in the duet")
        return data
    finally:
        page.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--1080-first", dest="swap", action="store_true",
                        help="Start at 1920 x 1080 to check for cold-start effects.")
    options = parser.parse_args()
    sizes = [SIZES[1], SIZES[0], SIZES[2]] if options.swap else SIZES
    sheets = [p for p in (ROOT / "static/characters/motions").glob("*.png")
              if p.name.startswith(("rice-", "jade-"))]
    report = {
        "sheets": len(sheets),
        "png_MiB": round(sum(p.stat().st_size for p in sheets) / 2**20, 2),
        "RGBA8_MiB": round(sum(pixels(p) * 4 for p in sheets) / 2**20, 2),
        "runs": [],
    }
    with tempfile.TemporaryDirectory() as tmp:
        env = {k: v for k, v in os.environ.items() if k.upper() not in ("OPENAI_API_KEY", "DEEPSEEK_API_KEY")}
        env["DRAGONLAB_DB"] = str(Path(tmp) / "test.db")
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
        url = f"http://127.0.0.1:{port}"
        args = [ROOT / ".venv/Scripts/python.exe", "-X", "utf8", "-m", "uvicorn", "app:app",
                "--port", str(port), "--host", "127.0.0.1", "--log-level", "error"]
        with subprocess.Popen(args, cwd=ROOT, env=env, creationflags=subprocess.CREATE_NO_WINDOW) as child:
            try:
                wait_for_offline_server(child, url)
                with sync_playwright() as pw:
                    browser = pw.chromium.launch(channel="chrome")
                    report["browser"] = browser.version
                    for size in sizes:
                        result = measure(browser, url, *size)
                        report["runs"].append(result)
                        print(json.dumps(result, ensure_ascii=False), flush=True)
                    browser.close()
            finally:
                child.terminate()
                child.wait(timeout=8)

    target = ROOT / "data" / time.strftime("stage-benchmark-%Y%m%d-%H%M%S.json")
    target.parent.mkdir(exist_ok=True)
    with target.open("x", encoding="utf8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)
    print(target)


if __name__ == "__main__":
    main()
