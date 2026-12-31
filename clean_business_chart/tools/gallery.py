"""
The gallery of the new charts (cbc.next): every supported test case drawn by Python, with two checks.

1. Python next to Power BI: the picture of the Power BI visual (its preview, read from the repository of the visuals
   on this computer; it is not part of this repository) beside the Python picture.
2. Python next to the previous approved Python picture (gallery-baseline/, part of the repository): a changed
   picture shows the approved one, the new one and the difference.

    python tools/gallery.py                     all supported cases; gallery/column/index.html
    python tools/gallery.py 03-acfc 73-multi    only the cases whose name contains one of these words
    python tools/gallery.py --all               every test case, also the ones Python does not support yet
    python tools/gallery.py --approve [names]   the pictures (of the last run) become the approved ones
    python tools/gallery.py --previews=<folder> the Power BI previews (default: ../powerbi-visuals/columnWithWaterfall/preview)

Approve only pictures that have been looked at.
"""

from __future__ import annotations

import html
import pathlib
import shutil
import sys
import time

from PIL import Image, ImageChops

PROJECT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT))

from clean_business_chart.next import ColumnChart  # noqa: E402
from clean_business_chart.next._canvas import font_family  # noqa: E402
from tests.next.powerbi import GOLDEN, call, load, supported_names  # noqa: E402

OUT = PROJECT / "gallery" / "column"
BASELINE = PROJECT / "gallery-baseline" / "column"


def compare(new: pathlib.Path, approved: pathlib.Path, diff: pathlib.Path) -> str:
    """"new" without an approved picture, "same", or "changed" (with a picture of the difference)"""
    if not approved.exists():
        return "new"
    a, b = Image.open(approved).convert("RGB"), Image.open(new).convert("RGB")
    if a.size == b.size and ImageChops.difference(a, b).getbbox() is None:
        return "same"
    width, height = max(a.width, b.width), max(a.height, b.height)
    new_picture = Image.new("RGB", (width, height), "white")
    new_picture.paste(b)
    old_picture = Image.new("RGB", (width, height), "white")
    old_picture.paste(a)
    # The new picture faded, the changed pixels in red
    changed = ImageChops.difference(new_picture, old_picture).convert("L").point(lambda v: 255 if v > 0 else 0)
    faded = Image.blend(new_picture.convert("L").convert("RGB"), Image.new("RGB", (width, height), "white"), 0.7)
    faded.paste(Image.new("RGB", (width, height), (255, 0, 0)), mask=changed)
    faded.save(diff)
    return "changed"


def main(args: list[str]) -> None:
    previews = pathlib.Path(next((a.split("=", 1)[1] for a in args if a.startswith("--previews=")),
                                PROJECT.parents[1] / "powerbi-visuals" / "columnWithWaterfall" / "preview"))
    words = [a for a in args if not a.startswith("--")]
    if "--approve" in args:
        names = [p.stem for p in OUT.glob("*.png") if not words or any(w in p.stem for w in words)]
        BASELINE.mkdir(parents=True, exist_ok=True)
        for name in names:
            shutil.copyfile(OUT / f"{name}.png", BASELINE / f"{name}.png")
        print(f"{len(names)} pictures approved in {BASELINE}")
        return
    names = [p.stem for p in sorted(GOLDEN.glob("*.json")) if p.name != "index.json"] if "--all" in args else supported_names()
    names = [n for n in names if not words or any(w in n for w in words)]
    (OUT / "diff").mkdir(parents=True, exist_ok=True)
    results = []
    started = time.time()
    for name in names:
        case = load(name)
        result = {"name": name, "title": case["title"], "issues": []}
        try:
            frame, renames, params = call(case)
            chart = ColumnChart(frame, columns=renames, **params)
            canvas = chart.draw_layout(case["size"]["width"], case["size"]["height"])
            canvas.save(OUT / f"{name}.png")
            result["issues"] = canvas.overlapping_texts()
            result["status"] = compare(OUT / f"{name}.png", BASELINE / f"{name}.png", OUT / "diff" / f"{name}.png")
        except Exception as error:  # a failing case is shown as a problem, the others go on
            result["issues"] = [f"FAILED: {type(error).__name__}: {error}"]
            result["status"] = "failed"
        results.append(result)
        print(f"  {name}.png{'  (' + str(len(result['issues'])) + ' problems)' if result['issues'] else ''}")
    write_index(results, previews)
    changed = [r for r in results if r["status"] != "same"]
    problems = [r for r in results if r["issues"]]
    print(f"\n{len(changed)} changed or new, {len(problems)} with problems, {len(results) - len(changed)} unchanged "
          f"({time.time() - started:.0f} s, font {font_family()})")
    for r in problems:
        print(f"  {r['name']}: {' | '.join(r['issues'][:3])}")
    print(f"Overview: {OUT / 'index.html'}")


def write_index(results: list[dict], previews: pathlib.Path) -> None:
    def picture(path: pathlib.Path, label: str) -> str:
        if not path.exists():
            return f'<div class="missing">{html.escape(label)}: none</div>'
        return f'<figure><figcaption>{html.escape(label)}</figcaption><img src="{path.as_uri()}" loading="lazy"></figure>'

    def entry(r: dict) -> str:
        name = r["name"]
        parts = [picture(OUT / f"{name}.png", "Python"), picture(previews / f"{name}.png", "Power BI")]
        if r["status"] == "changed":
            parts += [picture(BASELINE / f"{name}.png", "Python, approved"), picture(OUT / "diff" / f"{name}.png", "Difference (red)")]
        issues = "".join(f"<li>{html.escape(i)}</li>" for i in r["issues"])
        return (f'<section><h3>{html.escape(name)} – {html.escape(r["title"])} <span class="status">{r["status"]}</span></h3>'
                f'{f"<ul>{issues}</ul>" if issues else ""}<div class="row">{"".join(parts)}</div></section>')

    changed = [r for r in results if r["status"] in ("changed", "new", "failed")]
    problems = [r for r in results if r["issues"] and r not in changed]
    same = [r for r in results if r not in changed and r not in problems]
    page = f"""<!doctype html><html><head><meta charset="utf-8"><title>Clean Business Chart – gallery (column)</title>
<style>body{{font-family:sans-serif;margin:16px}} .row{{display:flex;gap:12px;flex-wrap:wrap}} figure{{margin:0}}
img{{max-width:560px;border:1px solid #ccc}} figcaption{{font-size:12px;color:#555}} .status{{font-size:12px;color:#a00}}
h3{{font-size:15px;margin:24px 0 6px}} .missing{{font-size:12px;color:#999;width:200px}}</style></head><body>
<h1>Gallery: column chart (cbc.next)</h1>
<p>{len(changed)} changed or new · {len(problems)} with problems · {len(same)} unchanged.
Left the Python picture, then the Power BI preview; a changed picture also shows the approved one and the difference.</p>
<h2>Changed or new ({len(changed)})</h2>{"".join(entry(r) for r in changed)}
<h2>Problems ({len(problems)})</h2>{"".join(entry(r) for r in problems)}
<details><summary>Unchanged ({len(same)})</summary>{"".join(entry(r) for r in same)}</details>
</body></html>"""
    (OUT / "index.html").write_text(page, encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1:])
