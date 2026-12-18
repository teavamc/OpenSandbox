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

W, H = 1600, 1000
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
    "ffmpeg -y -loglevel error -f rawvideo -pix_fmt rgb24 -s 1600x1000 -r 10 -i - -c:v libx264 -threads 4 -preset veryfast -crf 15 -pix_fmt yuv420p -movflags +faststart deliver/comparison.mp4".split(),
    stdin=subprocess.PIPE,
)
for k, (op, old, mid, end) in enumerate(
    [
        ("resume", "Paused", "Resuming", "Running"),
        ("pause", "Running", "Pausing", "Paused"),
    ]
):
    base = [Path(v + "-" + op) for v in ["before", "after"]]
    data = [json.loads((v / "trace.json").read_text()) for v in base]
    for idx in range(82):
        sec = (idx - 14) / 10
        img = Image.new("RGB", (W, H), bg)
        d = ImageDraw.Draw(img)
        put(48, 42, "OPENSANDBOX    /    CONSOLE", 22, blue, 1, 1)
        put(49, 98, ("01    Resume" if k == 0 else "02    Pause"), 42, text, 1)
        put(390, 101, f"{old}  →  {mid}  →  {end}", 26, dim, 0, 1)
        put(
            1552,
            40,
            "Chromium    /    Mock API    /    No manual refresh",
            21,
            dim,
            anchor="rm",
        )
        state = data[1]["frames"][idx][1]
        put(
            1552,
            99,
            "Mock API    " + state,
            30,
            green if state == end else blue,
            1,
            anchor="rm",
        )
        for j, x in enumerate([48, 816]):
            record = data[j]
            clock = record["frames"][idx][0] - record["click"]
            if idx == 14:
                clock = max(0, clock)
            n = sum(
                1
                for method, t, *rest in record["requests"]
                if method == "GET" and t is not None and t <= clock
            )
            c = green if j else amber
            roundbox(x, 145, 736, 734, 18, "#192b42")
            roundbox(x + 24, 168, 8, 28, 4, c)
            put(x + 46, 181, "After" if j else "Before", 28, c, 1)
            put(x + 710, 181, f"Status GETs after POST    {n}", 22, dim, anchor="rm")
            shot = Image.open(base[j] / f"{idx:03d}.png").convert("RGB")
            shot = shot.crop((212, 76, 852, 660)).resize(
                (704, 642), Image.Resampling.LANCZOS
            )
            img.paste(shot, (x + 16, 220))
            if 10 <= idx < 19:
                cx = x + 16 + int(((539 if not k else 453) - 212) * 1.1)
                cy = 220 + int((623 - 76) * 1.1)
                radius = int(19 + abs(idx - 13) * 3)
                d.ellipse(
                    (cx - radius, cy - radius, cx + radius, cy + radius),
                    outline="#216de3",
                    width=4,
                )
            if sec >= 4.3:
                d.rounded_rectangle(
                    (x + 16 + 412, 220 + 258, x + 16 + 516, 220 + 312),
                    radius=8,
                    outline="#05966d" if j else "#e17925",
                    width=3,
                )
                if not k:
                    d.rounded_rectangle(
                        (x + 16 + 507, 220 + 577, x + 16 + 586, 220 + 627),
                        radius=9,
                        outline="#05966d" if j else "#e17925",
                        width=3,
                    )
                else:
                    d.rounded_rectangle(
                        (x + 16 + 307, 220 + 577, x + 16 + 410, 220 + 627),
                        radius=9,
                        outline="#05966d" if j else "#e17925",
                        width=3,
                    )
        if sec < 0:
            desc = f"Click {op.title()} once in each build."
        elif sec < 2.7:
            desc = (
                "HTTP 202 accepted. The mock API completes the operation after 2.7 s."
            )
        elif sec < 4.2:
            desc = f"The mock API now reports {end}. Watch the next status read."
        else:
            desc = (
                "After the fix, the page shows Running and enables Shell."
                if not k
                else "After the fix, the page shows Paused and enables Resume."
            )
        put(50, 931, desc, 31, text, 1)
        put(
            1550,
            930,
            ("Ready" if sec < 0 else f"+ {sec:.1f} s"),
            27,
            dim,
            1,
            anchor="rm",
        )
        roundbox(48, 978, 1504, 5, 2, "#293c54")
        roundbox(48, 978, max(4, int(1504 * (idx + 1) / 82)), 5, 2, green)
        if idx == 72:
            img.save(f"deliver/{op}.png")
        proc.stdin.write(img.tobytes())
proc.stdin.close()
assert proc.wait() == 0
