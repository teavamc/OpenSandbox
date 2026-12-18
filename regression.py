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

"""Run with Python Playwright and the two local Vite builds in before/ and after/."""

import re
import shutil
import sys

from demo import btn, page_for, sample, sync_playwright


def run(b, rev, case):
    opts = {"delay": 0.7}
    if case == "slow":
        opts.update(delay=2.7)
    if case == "pause":
        opts.update(action="pause")
    if case == "lag":
        opts.update(lag=0.9, delay=3.0)
    if case == "admin":
        opts.update(admin=True)
    if case == "immediate":
        opts.update(delay=0)
    if case == "failed":
        opts.update(mode="failed")
    if case == "error":
        opts.update(mode="error", delay=100)
    if case == "switch":
        opts.update(admin=True, delay=100)
    if case in ["timeout", "navigate", "manual", "hung"]:
        opts.update(delay=100)
    p, c, cur = page_for(b, rev, **opts)
    err = []
    p.on("pageerror", lambda e: err.append(str(e)))
    try:

        def reads():
            return [r for r in c["log"] if r[0] == "GET" and r[1] != None]

        if case == "entry":
            c["t0"] = __import__("time").monotonic()
            p.reload()
            p.locator(".ant-tag", has_text="Resuming").wait_for()
            p.wait_for_timeout(2400)
            assert sample(p) == ["Running", True]
            assert all(r[0] == "GET" for r in c["log"])
            return "observed in-progress state on entry"
        if case == "idle":
            p.wait_for_timeout(2300)
            assert len(c["log"]) == 1
            return "stable entry: one GET"
        if case in ("timeout", "hung"):
            p.clock.install()
        held = []
        if case == "hung":

            def delayed(rt):
                if c["t0"] and reads():
                    held.append(rt)
                    return
                rt.fallback()

            p.route(re.compile(".*/api/sandboxes/sbx-042$"), delayed)
        btn(p, "Pause" if case == "pause" else "Resume").click()
        p.wait_for_timeout(200)
        assert len([r for r in c["log"] if r[0] == "POST"]) == 1
        if case == "lag":
            assert sample(p) == ["Paused", False]
            assert not btn(p, "Resume").is_enabled()
        if case == "switch" or case == "navigate":
            dest = (
                "/sandboxes/sbx-042?tenant=other"
                if case == "switch"
                else "/sandboxes/second"
            )
            p.evaluate(
                "dest=>{history.pushState({},'',dest);dispatchEvent(new PopStateEvent('popstate'))}",
                dest,
            )
            p.wait_for_timeout(2500)
            assert sample(p) == ["Paused", False]
            assert len(reads()) == 2 and (
                "other" in reads()[-1][4] or "second" in reads()[-1][3]
            )
            return "old target stopped"
        if case in ("timeout", "hung"):
            p.clock.fast_forward(2200)
            p.wait_for_timeout(100)
            p.clock.fast_forward(120000)
            p.wait_for_timeout(150)
            assert "Status refresh timed out" in p.locator("body").inner_text()
            num = len(reads())
            p.clock.fast_forward(6000)
            p.wait_for_timeout(100)
            assert num == len(reads())
            if case == "hung":
                assert len(held) == 1
                held[0].abort()
                p.wait_for_timeout(100)
                assert p.locator(".ant-message-error").count() == 0
            return "timeout and cleanup"
        if case == "manual":
            c["delay"] = 0
            btn(p, "Refresh").click()
            p.wait_for_timeout(2400)
            assert sample(p) == ["Running", True] and len(reads()) == 2
            return "refresh cancels prior timer"
        if case == "error":
            p.wait_for_timeout(2350)
            assert "Fixture unavailable" in p.locator("body").inner_text()
            p.wait_for_timeout(2250)
            assert len(reads()) == 2
            return "one error, no loop"
        expected = (
            ["Paused", False]
            if case == "pause"
            else ["Failed", False]
            if case == "failed"
            else ["Running", True]
        )
        if case == "failed":
            p.wait_for_timeout(2200)
            assert p.locator(".ant-message-error").count() == 1
        p.wait_for_timeout(4400 if case in ("slow", "lag") else 2450)
        assert sample(p) == expected, (sample(p), expected)
        if case == "admin":
            assert all(
                r[3].startswith("/api/admin/") and r[4] == "tenant=studio"
                for r in c["log"]
            )
        if case in ("resume", "slow", "pause", "lag", "admin"):
            p.wait_for_timeout(2150)
        assert len(reads()) == (
            3 if case in ("slow", "lag") else 1 if case == "immediate" else 2
        )
        assert len([r for r in c["log"] if r[0] == "POST"]) == 1
        assert not err, err
        return str(sample(p))
    finally:
        p.close()


if __name__ == "__main__":
    rev = sys.argv[1]
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=shutil.which("chromium"))
        failures = []
        for case in (
            sys.argv[2:]
            or "resume pause immediate lag admin failed error manual navigate switch timeout hung entry idle".split()
        ):
            try:
                print("PASS", case, run(b, rev, case), flush=True)
            except Exception as e:
                print("FAIL", case, str(e), flush=True)
                failures.append(case)
        b.close()
        if failures:
            sys.exit(1)
