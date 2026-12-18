# Pause and resume in the OpenSandbox console

- [Unmodified console](https://github.com/opensandbox-group/OpenSandbox/commit/491bd14773ab55a7b7113e92659eb66363515d43)
- [Patched console](https://github.com/teavamc/OpenSandbox/commit/b4cc71126f014742727211a7f529367dee852fc4)
- [Recording (MP4)](comparison.mp4) · [Requests and readbacks](requests.json) · [Browser checks](results.txt)

![The old page stays in transition while the new page reaches Running or Paused](compare.gif)

## What changed

Click Resume on a paused sandbox or Pause on a running one. The API accepts either request with an empty HTTP 202. The first GET sees an intermediate state. Without another GET the old page cannot tell that the operation finished. The [lifecycle API](https://github.com/opensandbox-group/OpenSandbox/blob/491bd14773ab55a7b7113e92659eb66363515d43/specs/sandbox-lifecycle.yml#L1259-L1320) directs callers to poll the sandbox resource.

The mock changes state 2.7 seconds after accepting the POST. The table shows one real-time recording per action and build. Each row includes exactly one POST. GET counts exclude initial load and the independent readback and manual refresh performed after the recording.

| Action | Build | GETs after POST (seconds) | UI at ~6.7 s | Shell | Independent GET | After manual refresh |
| --- | --- | --- | --- | --- | --- | --- |
| Resume | Before | 0.008 | Resuming | Disabled | Running | Running |
| Resume | After | 0.022, 2.037, 4.057 | Running | Enabled | Running | Running |
| Pause | Before | 0.010 | Pausing | Disabled | Paused | Paused |
| Pause | After | 0.019, 2.040, 4.046 | Paused | Disabled | Paused | Paused |

The screenshots and requests come from Chromium at 1220 × 820 with English labels. The two recordings play at normal speed with the same viewport crop. The outlines, captions and GET counters are annotations. The mock API uses synthetic data and no remote services. No live cluster or actual shell session was used. Timings are observations on this machine, not latency guarantees.

## Reproduce

Use a clone of teavamc/OpenSandbox with both revisions available. Download the evidence files into a separate directory and set EVIDENCE to its absolute path. Run the following in a clean checkout with Node.js and Python installed.

```sh
for build in before after; do
  rev=491bd14773ab55a7b7113e92659eb66363515d43
  if [ "$build" = after ]; then rev=b4cc71126f014742727211a7f529367dee852fc4; fi
  git worktree add --detach "$EVIDENCE/source-$build" "$rev"
  (cd "$EVIDENCE/source-$build/console/web" && npm ci && npm run build && cp -R dist "$EVIDENCE/$build")
done
cd "$EVIDENCE"
python -m venv .venv
. .venv/bin/activate
python -m pip install playwright==1.62.0
python -m playwright install chromium
python demo.py before
python demo.py after
python regression.py before immediate idle
python regression.py after
```

Each demo run records the page and request timeline in the corresponding action directories. The regression script also accepts individual cases. Running `python regression.py before resume pause` should fail on the original build. The immediate completion and idle controls pass on both builds. The patched build passed 14 browser cases. The timeout cases advance the browser clock. The two video segments use real elapsed time.

The test environment used Node.js 24.22.3, npm 11.19.1, Python 3.12.14, Playwright 1.62.0 and Chromium 156.0.8078.79 on Linux. The fixture uses the system chromium executable when available. For optional video composition, install Pillow and FFmpeg with libx264 and the DejaVu Sans fonts, create a deliver directory and run `python compose.py`.
