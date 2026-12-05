"""Convert Project1_Report.md (+ the two spec appendices) to Project1_Report.pdf.

Markdown -> HTML with the `markdown` package, then HTML -> PDF with a headless Chromium-family
browser (Brave here). Image paths in the report stay relative, so the diagrams are included.

Setup (once):
    python3 -m venv ~/.local/share/project1-report-venv
    ~/.local/share/project1-report-venv/bin/pip install markdown
Run (from HW/Project1):
    ~/.local/share/project1-report-venv/bin/python scripts/make_report_pdf.py [--out FILE.pdf]
"""
import argparse
import shutil
import subprocess
import sys
from pathlib import Path

import markdown

PROJECT = Path(__file__).resolve().parent.parent
APPENDICES = [("Appendix A — CSkipA16 specification (v1)", "CSkipA/spec_versions/adder16_spec_v1.md"),
              ("Appendix B — KSA16 specification (v1)", "KSA/spec_versions/adder16_spec_v1.md")]

CSS = """
@page { size: A4; margin: 16mm 15mm; }
body { font-family: "DejaVu Sans", Arial, sans-serif; font-size: 10pt; line-height: 1.4; color: #111; }
h1 { font-size: 17pt; border-bottom: 2px solid #333; padding-bottom: 4px; }
h2 { font-size: 13pt; margin-top: 18px; border-bottom: 1px solid #bbb; }
h3 { font-size: 11pt; }
table { border-collapse: collapse; width: 100%; margin: 8px 0; font-size: 8.5pt; page-break-inside: avoid; }
th, td { border: 1px solid #999; padding: 3px 5px; vertical-align: top; }
th { background: #eee; }
code { font-family: "DejaVu Sans Mono", monospace; font-size: 8.5pt; background: #f3f3f3; padding: 0 2px; }
pre { background: #f3f3f3; padding: 6px; font-size: 8pt; white-space: pre-wrap; page-break-inside: avoid; }
pre code { background: none; }
blockquote { border-left: 3px solid #888; margin: 8px 0; padding: 2px 10px; color: #333; background: #fafafa; }
img { max-width: 100%; max-height: 95mm; display: block; margin: 6px auto; }
.appendix { page-break-before: always; }
"""


def find_browser():
    for name in ("brave", "chromium", "google-chrome-stable", "google-chrome"):
        if shutil.which(name):
            return shutil.which(name)
    sys.exit("No Chromium-family browser found for PDF printing.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(PROJECT / "Project1_Report.pdf"))
    ap.add_argument("--no-appendices", action="store_true")
    args = ap.parse_args()

    md = markdown.Markdown(extensions=["tables", "fenced_code", "sane_lists"])
    body = md.convert((PROJECT / "Project1_Report.md").read_text())
    if not args.no_appendices:
        for title, rel in APPENDICES:
            md.reset()
            spec = (PROJECT / rel).read_text()
            body += f'<div class="appendix"><h1>{title}</h1>{md.convert(spec)}</div>'
    html = (f"<!doctype html><html><head><meta charset='utf-8'><title>Project 1 Report</title>"
            f"<style>{CSS}</style></head><body>{body}</body></html>")
    # Temporary HTML next to the report, so relative image paths resolve exactly as in the .md.
    html_path = PROJECT / ".Project1_Report.render.html"
    html_path.write_text(html)
    out = Path(args.out).resolve()
    try:
        r = subprocess.run([find_browser(), "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                            f"--print-to-pdf={out}", html_path.as_uri()],
                           capture_output=True, text=True, timeout=120)
    finally:
        html_path.unlink(missing_ok=True)
    if not out.exists() or out.stat().st_size == 0:
        sys.exit(f"PDF not produced.\n{r.stdout}\n{r.stderr}")
    print(f"wrote {out} ({out.stat().st_size // 1024} KiB)")


if __name__ == "__main__":
    main()
