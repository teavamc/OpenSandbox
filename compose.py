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

import functools
import json
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H = 1600, 900
bg = "#0c1829"
text = "#f4f8ff"
dim = "#a9bbd1"
green = "#5ee3bb"
amber = "#ffb779"
blue = "#92c8ff"


@functools.lru_cache(None)
def font(size, bold=0, mono=0):
    name = (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans"
        + ("Mono" if mono else "")
        + ("-Bold" if bold else "")
        + ".ttf"
    )
    return ImageFont.truetype(name, size, index=0)


def put(x, y, s, size, c=text, b=0, mono=0, anchor="lm"):
    d.text((x, y), s, font=font(size, b, mono), fill=c, anchor=anchor)


def roundbox(x, y, w, h, r, c):
    d.rounded_rectangle((x, y, x + w - 1, y + h - 1), r, fill=c)


proc = subprocess.Popen(
    "ffmpeg -y -loglevel error -f rawvideo -pix_fmt rgb24 -s 1600x900 -r 10 -i - -c:v libx264 -threads 4 -preset veryfast -crf 16 -pix_fmt yuv420p -movflags +faststart evidence/comparison.mp4".split(),
    stdin=subprocess.PIPE,
)
summary = []
for k, (role, final) in enumerate([("tenant", "Ready"), ("admin", "Failed")]):
    folders = [Path(build + "-" + role) for build in ("before", "after")]
    traces = [json.loads((folder / "trace.json").read_text()) for folder in folders]
    for trace in traces:
        summary.append(
            {key: value for key, value in trace.items() if key not in ("frames", "box")}
        )
    for i in range(85):
        t = (i - 15) / 10
        img = Image.new("RGB", (W, H), bg)
        d = ImageDraw.Draw(img)
        put(48, 40, "OPENSANDBOX    /    CONSOLE    /    SNAPSHOTS", 22, blue, 1, 1)
        put(
            48,
            97,
            "01   Tenant   /   Successful capture"
            if k == 0
            else "02   Admin   /   Failed capture",
            39,
            text,
            1,
        )
        put(
            1552,
            40,
            "Chromium   /   Mock BFF   /   No manual refresh",
            22,
            dim,
            anchor="rm",
        )
        state = "Waiting" if t < 0 else "Creating" if t < 2.7 else final
        put(
            1552,
            98,
            "API state    " + state,
            31,
            green if state == "Ready" else amber if state == "Failed" else blue,
            1,
            anchor="rm",
        )
        for j, x in enumerate([48, 816]):
            record = traces[j]
            idx = min(range(86), key=lambda n: abs(record["frames"][n] - t))
            elapsed = record["frames"][idx]
            gets = sum(
                1
                for method, path, query, sec, status in record["requests"]
                if method == "GET" and path.endswith("/snap-042") and sec <= elapsed
            )
            tone = green if j else amber
            roundbox(x, 145, 736, 612, 18, "#192b42")
            roundbox(x + 23, 168, 7, 28, 3, tone)
            put(x + 44, 181, "After" if j else "Before", 28, tone, 1)
            put(x + 709, 181, f"Snapshot GETs    {gets}", 23, dim, anchor="rm")
            with Image.open(folders[j] / f"{idx:03d}.png") as shot:
                shot = shot.convert("RGB")
                img.paste(
                    shot.crop((216, 0, 1096, 520)).resize(
                        (704, 416), Image.Resampling.LANCZOS
                    ),
                    (x + 16, 218),
                )
                if t > 0.7:
                    d.rounded_rectangle(
                        (x + 363, 383, x + 438, 416),
                        radius=6,
                        outline="#04775a" if j else "#c2691b",
                        width=3,
                    )
                    put(x + 27, 692, "Status in console", 24, text, 1)
                    img.paste(
                        shot.crop((646, 204, 772, 251)).resize(
                            (252, 94), Image.Resampling.LANCZOS
                        ),
                        (x + 457, 646),
                    )
                else:
                    put(
                        x + 27,
                        692,
                        "1 POST   /   Capture requested"
                        if t >= 0
                        else "Ready to submit",
                        24,
                        dim,
                    )
                if 12 <= i <= 17:
                    r = 17 + abs(15 - i) * 4
                    d.ellipse(
                        (x + 291 - r, 490 - r, x + 291 + r, 490 + r),
                        outline="#0a4690",
                        width=4,
                    )
        subtitle = (
            "Click Create once in each build."
            if t < 0
            else "HTTP 202 accepted. The snapshot is being created."
            if t < 2.7
            else f"The API now reports {final}. Watch the next snapshot read."
            if t < 4.4
            else f"The original row still shows Creating. The updated row shows {final}."
        )
        put(48, 814, subtitle, 29, text, 1)
        put(
            1552, 814, f"+ {t:.1f} s" if t >= 0 else "Start", 26, dim, 1, 1, anchor="rm"
        )
        roundbox(48, 862, 1504, 5, 2, "#293c54")
        roundbox(48, 862, int(1504 * (i + 1) / 85), 5, 2, green)
        if i in [10, 69]:
            img.save(f"{role}-{i}.png")
        proc.stdin.write(img.tobytes())
proc.stdin.close()
assert proc.wait() == 0
Path("evidence/requests.json").write_text(json.dumps(summary, indent=2) + "\n")
