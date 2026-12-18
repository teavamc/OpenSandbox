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

"""Record real-time Chromium screens and BFF request timings on each production build."""

import json
import os
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent


def record(browser, build, admin):
    final = "Failed" if admin else "Ready"
    name = "admin" if admin else "tenant"
    folder = ROOT / f"{build}-{name}"
    folder.mkdir(exist_ok=True)
    page = browser.new_page(locale="en-US", viewport={"width": 1120, "height": 700})
    page.set_default_timeout(6000)
    start = None
    calls = []
    delay = 2.7
    prefix = "/api/admin" if admin else "/api"
    detail = prefix + "/snapshots/snap-042" + ("?tenant=studio" if admin else "")

    def route(r):
        nonlocal start
        url = urlsplit(r.request.url)
        if url.netloc != "console.test":
            return r.abort()
        if not url.path.startswith("/api/"):
            path = url.path[1:] if url.path.startswith("/assets/") else "index.html"
            return r.fulfill(path=ROOT / build / path)
        if url.path == "/api/auth/me":
            return r.fulfill(
                json={"role": name, "tenant": "studio", "namespace": "studio"}
            )
        if (
            not url.path.startswith(prefix + "/snapshot")
            and "/sandboxes/" not in url.path
        ):
            return r.fulfill(json={"items": []})
        if r.request.method == "POST":
            assert start is None and url.path == prefix + "/sandboxes/sbx-042/snapshots"
            start = time.monotonic()
        elapsed = round(time.monotonic() - start, 3) if start else None
        state = final if elapsed is not None and elapsed >= delay else "Creating"
        snapshot = {
            "id": "snap-042",
            "name": "workspace",
            "sandboxId": "sbx-042",
            "status": {"state": state},
            "createdAt": "2026-12-18T12:00:00Z",
        }
        calls.append([r.request.method, url.path, url.query, elapsed, state])
        if r.request.method == "POST":
            return r.fulfill(status=202, json=snapshot)
        if url.path.endswith("/snap-042"):
            return r.fulfill(json=snapshot)
        return r.fulfill(
            json={
                "items": [snapshot] if start else [],
                "pagination": {"totalItems": int(bool(start))},
            }
        )

    page.route("**/*", route)
    page.goto("http://console.test/snapshots")
    if admin:
        page.get_by_placeholder("Tenant name").fill("studio")
    page.get_by_role("button", name="Create from Sandbox").click()
    dialog = page.get_by_role("dialog")
    dialog.locator("input").first.fill("sbx-042")
    dialog.locator("input").nth(1).fill("workspace")
    button = dialog.get_by_role("button", name="Create", exact=True)
    button.hover()
    page.wait_for_timeout(300)
    stamps = []
    t0 = time.monotonic()
    for i in range(86):
        if i == 15:
            button.click()
            page.mouse.move(25, 30)
        stamps.append(time.monotonic())
        page.screenshot(path=folder / f"{i:03d}.png")
        page.wait_for_timeout(
            max(1, int((t0 + (i + 1) * 0.1 - time.monotonic()) * 1000))
        )
    times = [round(s - start, 3) for s in stamps]
    tag = page.locator("tbody .console-semantic-tag").first
    observed = tag.inner_text()
    box = tag.bounding_box()
    trace = dict(
        build=build,
        role=name,
        transition_s=delay,
        expected=final,
        observed=observed,
        requests=calls.copy(),
        last_frame_s=times[-1],
    )
    trace["readback"] = page.evaluate(
        "async path => (await (await fetch(path)).json()).status.state", detail
    )
    print(json.dumps(trace), flush=True)
    assert trace["readback"] == final and observed == (
        "Creating" if build == "before" else final
    )
    (folder / "trace.json").write_text(
        json.dumps({**trace, "frames": times, "box": box}, indent=2)
    )
    page.close()


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
        for admin in [False, True]:
            record(browser, sys.argv[1], admin)
        browser.close()
