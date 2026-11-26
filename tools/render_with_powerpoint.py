"""Developer-only visual QA: render .pptx decks to PNG slides and PDF using an installed
Microsoft PowerPoint (Windows, via COM automation). Not used by the engine or the API.

    python tools/render_with_powerpoint.py output/bravo_cxo_sample.pptx [more.pptx ...] [--out qa_render]

Requires: pip install pywin32  (the optional 'render-qa' extra).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

PP_SAVE_AS_PDF = 32
MSO_FALSE = 0


def render(paths: list[Path], out_dir: Path, width: int = 1600) -> int:
    try:
        import win32com.client  # type: ignore
    except ImportError:
        print("pywin32 is not installed; run: pip install pywin32", file=sys.stderr)
        return 2
    out_dir = out_dir.resolve()  # PowerPoint COM requires absolute paths
    out_dir.mkdir(parents=True, exist_ok=True)
    app =win32com.client.DispatchEx("PowerPoint.Application")
    try:
        for p in paths:
            src = p.resolve()
            deck_dir = out_dir / src.stem
            deck_dir.mkdir(parents=True, exist_ok=True)
            pres = app.Presentations.Open(str(src), True, False, False)  # ReadOnly, Untitled, WithWindow
            try:
                height = int(width * pres.PageSetup.SlideHeight / pres.PageSetup.SlideWidth)
                for i in range(1, pres.Slides.Count + 1):
                    pres.Slides(i).Export(str(deck_dir / f"slide_{i:02d}.png"), "PNG", width, height)
                pres.SaveAs(str((out_dir / f"{src.stem}.pdf").resolve()), PP_SAVE_AS_PDF)
                print(f"{src.name}: {pres.Slides.Count} slides -> {deck_dir}")
            finally:
                pres.Close()
    finally:
        app.Quit()
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("decks", nargs="+", type=Path)
    ap.add_argument("--out", type=Path, default=Path("qa_render"))
    ap.add_argument("--width", type=int, default=1600)
    a = ap.parse_args()
    return render(a.decks, a.out, a.width)


if __name__ == "__main__":
    sys.exit(main())
