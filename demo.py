# Copyright 2026 The OpenSandbox Authors
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import json
import re
import shutil
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).parent.resolve()
URL = "http://console.test"
labels = {
    "Running": "Running",
    "Resuming": "Resuming",
    "Paused": "Paused",
    "Pausing": "Pausing",
    "Failed": "Failed",
}


def page_for(
    b, rev, action="resume", delay=2.7, lag=0, admin=False, mode="ok", lang="en-US"
):
    pg = b.new_page(
        viewport={"width": 1220, "height": 820}, locale=lang, device_scale_factor=1
    )
    pg.set_default_timeout(5000)
    old, mid, end = (
        ("Paused", "Resuming", "Running")
        if action == "resume"
        else ("Running", "Pausing", "Paused")
    )
    ctx = dict(t0=None, log=[], delay=delay, lag=lag, mode=mode, admin=admin)

    def current():
        if ctx["t0"] is None:
            return old
        dt = time.monotonic() - ctx["t0"]
        if dt < ctx["lag"]:
            return old
        if dt < ctx["delay"]:
            return mid
        return "Failed" if ctx["mode"] == "failed" else end

    def route(rt):
        req = rt.request
        u = urlparse(req.url)
        path = u.path
        if u.netloc != "console.test":
            return rt.abort()
        if not path.startswith("/api/"):
            name = path.lstrip("/") if path.startswith("/assets/") else "index.html"
            return rt.fulfill(path=ROOT / rev / name)
        if path == "/api/auth/me":
            return rt.fulfill(
                json={
                    "role": "admin" if admin else "tenant",
                    "tenant": "studio",
                    "namespace": "studio",
                }
            )
        if "sandboxes/" not in path:
            return rt.fulfill(json={"items": []})
        if req.method == "POST":
            assert path.endswith("/" + action)
            ctx["t0"] = time.monotonic()
        t = None if ctx["t0"] is None else round(time.monotonic() - ctx["t0"], 3)
        state = current()
        ctx["log"].append([req.method, t, state, path, u.query])
        if req.method == "POST":
            return rt.fulfill(status=202, body="")
        if ctx["mode"] == "error" and t is not None and t > 0.4:
            return rt.fulfill(status=503, json={"message": "Fixture unavailable"})
        if "tenant=other" in u.query or path.endswith("/second"):
            state = "Paused"
        return rt.fulfill(
            json={
                "id": path.split("/")[-1],
                "metadata": {
                    "name": "studio-demo" if "other" not in u.query else "second-tenant"
                },
                "image": {"uri": "ubuntu:24.04"},
                "entrypoint": ["sleep", "infinity"],
                "status": {"state": state, "message": state},
                "runtimeSummary": {"wallClockSeconds": 252, "remainingSeconds": 3348},
                "expiresAt": "2026-12-18T13:00:00Z",
            }
        )

    pg.route("**/*", route)
    pg.on("pageerror", lambda e: print("page error:", e))
    pg.goto(URL + "/sandboxes/sbx-042" + ("?tenant=studio" if admin else ""))
    pg.locator("h4", has_text="studio-demo").wait_for()
    pg.wait_for_timeout(350)
    return pg, ctx, current


def btn(pg, txt):
    return pg.get_by_role(
        "button", name=re.compile("^" + "\\s*".join(list(txt)) + "$")
    ).first


def sample(pg):
    return [pg.locator(".ant-tag").first.inner_text(), btn(pg, "Shell").is_enabled()]


def demo(b, rev, action):
    pg, c, cur = page_for(b, rev, action)
    folder = ROOT / (rev + "-" + action)
    folder.mkdir(exist_ok=True)
    target = btn(pg, "Resume" if action == "resume" else "Pause")
    print(target.bounding_box(), flush=True)
    target.hover()
    t = time.monotonic()
    times = []
    for i in range(82):
        if i == 14:
            target.click()
            pg.mouse.move(35, 25)
        now = time.monotonic()
        pg.screenshot(path=folder / f"{i:03d}.png")
        times.append([round(now - t, 3), cur()])
        pg.wait_for_timeout(max(1, int(1000 * (t + (i + 1) * 0.10 - time.monotonic()))))
    res = {
        "observed": sample(pg),
        "expected": cur(),
        "requests": c["log"][:],
        "click": round(c["t0"] - t, 3),
        "frames": times,
    }
    res["api_readback"] = pg.evaluate(
        "async ()=>(await (await fetch('/api/sandboxes/sbx-042')).json()).status.state"
    )
    btn(pg, "Refresh").click()
    pg.wait_for_timeout(450)
    res["after_refresh"] = sample(pg)
    print({k: v for k, v in res.items() if k != "frames"}, flush=True)
    (folder / "trace.json").write_text(json.dumps(res, ensure_ascii=False, indent=2))
    pg.close()


if __name__ == "__main__":
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=shutil.which("chromium"))
        for act in ["resume", "pause"]:
            demo(b, sys.argv[1], act)
        b.close()
