# Snapshot creation in the OpenSandbox console

[Before](https://github.com/opensandbox-group/OpenSandbox/commit/491bd14773ab55a7b7113e92659eb66363515d43) · [After](https://github.com/teavamc/OpenSandbox/commit/7809673ce4b85a2c0d86b27314970d0213ccf786) · [MP4](comparison.mp4) · [Request trace](requests.json) · [Test results](results.txt)

![Tenant and admin views before and after a snapshot creation request](compare.gif)

## What the recording shows

Open Snapshots and select Create from Sandbox. Submit once. For an admin, select tenant `studio` first. The [lifecycle spec](https://github.com/opensandbox-group/OpenSandbox/blob/491bd14773ab55a7b7113e92659eb66363515d43/specs/sandbox-lifecycle.yml#L1225-L1234) says to poll the snapshot by ID while its state is Creating. The mock BFF accepts the POST with HTTP 202 and changes state after 2.7 seconds. Each build sends one POST and one list refresh per scenario.

| Scenario | Build | Snapshot detail GETs after POST (s) | Last visible state at about 7 s | Independent GET |
| --- | --- | --- | --- | --- |
| Tenant | Before | None | Creating | Ready |
| Tenant | After | 2.011, 4.017 | Ready | Ready |
| Admin | Before | None | Creating | Failed |
| Admin | After | 2.014, 4.026 | Failed | Failed |

These are request times from one recording per scenario and build. The GET counter excludes the list request and the independent readback after the last frame. Both admin reads retain the selected tenant. For an immediately Ready response, neither build needs a detail GET.

Chromium rendered each production bundle at 1120 × 700 in English. Both panels show the same crop at normal speed. The enlarged status labels come from the corresponding browser frames. Captions, counters and outlines are annotations. The mock uses synthetic data. No live cluster, real capture operation or credentials were involved.

## Reproduce

Clone teavamc/OpenSandbox with the fix branch available. Check out this evidence commit into a separate directory, set `EVIDENCE` to its absolute path, then run the following from the source checkout.

```sh
for build in before after; do
  rev=491bd14773ab55a7b7113e92659eb66363515d43
  if [ "$build" = after ]; then rev=7809673ce4b85a2c0d86b27314970d0213ccf786; fi
  git worktree add --detach "$EVIDENCE/src-$build" "$rev"
  (cd "$EVIDENCE/src-$build/console/web" && npm ci && npm run build && cp -R dist "$EVIDENCE/$build")
done
cd "$EVIDENCE"
python -m venv .venv
. .venv/bin/activate
python -m pip install playwright==1.62.0 Pillow==13.0.0
python -m playwright install chromium
python src-after/console/web/tests/snapshot_progress.py -v
python record.py before
python record.py after
mkdir -p evidence
python compose.py
```

For the negative control, copy the [same test script](https://github.com/teavamc/OpenSandbox/blob/7809673ce4b85a2c0d86b27314970d0213ccf786/console/web/tests/snapshot_progress.py) to `src-before/console/web/tests/` and run it with `-v SnapshotProgress.test_ready SnapshotProgress.test_admin_failure SnapshotProgress.test_immediate`. Expect both asynchronous checks to time out waiting for a detail GET and the immediate control to pass. The tests advance the browser clock. The recordings use real elapsed time.

The recorded environment used Node.js 24.22.3, npm 11.19.1, Python 3.12.14 and Chromium 156.0.8078.79 on Linux. Set CHROMIUM_PATH to use system Chromium. Composition requires FFmpeg with libx264 and DejaVu Sans fonts.
