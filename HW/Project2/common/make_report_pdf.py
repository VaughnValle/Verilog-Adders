"""Print report.md and its local plots with Python-Markdown and WeasyPrint."""
from pathlib import Path
import re

import markdown
from weasyprint import HTML

ROOT = Path(__file__).resolve().parents[1]

CSS = """
@page {
  size: A4;
  margin: 17mm 16mm;
  @top-left { content: "DIGITAL DESIGN    /    PROJECT 2"; }
  @top-right { content: "VERILOG   +   YOSYS"; }
  @bottom-left { content: "VaughnValle     /     16-bit adder optimization"; }
  @bottom-right { content: counter(page) "    /    " counter(pages); }
  font: 600 8pt 'Open Sans', sans-serif;
  color: #506b7e;
}
body { margin: 0; color: #1d3041; font: 10.4pt/1.44 'Open Sans', sans-serif;
       font-variant-numeric: tabular-nums; }
h1, h2 { color: #112f48; line-height: 1.15; letter-spacing: -.35pt; }
h1 { font-size: 25pt; margin: 0 0 14pt; border-top: 3pt solid #097969; padding-top: 12pt; }
h1 + p { font-size: 11pt; padding: 9pt 11pt; border-left: 3pt solid #097969; background: #eef7f5; }
h1 + p + p, h1 + p + p + p { font-size: 9pt; color: #465e71; margin: 4pt 0; }
h2 { font-size: 16pt; margin: 17pt 0 9pt; border-top: 1pt solid #98b5c3; padding-top: 9pt; }
h3 { color: #006c61; font-size: 12pt; margin: 14pt 0 6pt; }
h2, h3 { break-after: avoid; }
section + section { break-before: page; }
section > :first-child { margin-top: 0; border-top: 2.5pt solid #097969; }
section > h3:first-child { font-size: 15pt; padding-top: 9pt; }
p { margin: 0 0 8pt; }
ul { padding-left: 15pt; }
li { margin: 0 0 6pt; }
li::marker { color: #007a68; }
table { width:100%; border-collapse:collapse; font-size: 8.6pt; margin: 10pt 0 13pt; break-inside:avoid; }
th,td { padding: 4pt; border-bottom: .5pt solid #cbd8df; vertical-align:top; text-align:left; }
th { color:white; background:#183d56; font-weight:600; }
tr:nth-child(even) { background:#f0f5f7; }
.baselines th, .baselines td code { white-space:nowrap; }
.baselines td:last-child { font-size:8pt; }
section:nth-child(5), section:nth-child(6) { font-size: 9.7pt; line-height:1.36; }
.results { font-size:9.5pt; line-height:1.34; }
.results table { font-size:7.8pt; margin: 7pt 0; }
.results td, .results th { padding:2.4pt 3pt; }
.results :is(td,th):nth-child(n+5):nth-child(-n+9) { text-align:right; }
.results td:nth-child(4) { white-space:nowrap; }
.results h3 { margin: 7pt 0 5pt; }
.results p { margin-bottom:6pt; }
.frontier { color:#016958; font-weight:700; }
.violation { color:#aa3924; font-weight:700; }
img { display:block; width: 135mm; margin: 5pt auto; }
code { font: 0.89em 'DejaVu Sans Mono', monospace; color:#174767; overflow-wrap:anywhere; }
pre { background:#edf3f6; border-left: 2pt solid #326482; padding:11pt; margin: 12pt 0; }
pre code { font-size:8.7pt; line-height:1.42; white-space:pre-wrap; }
"""

def main():
    body = markdown.markdown((ROOT / "report.md").read_text(), extensions=["tables", "fenced_code"])
    # Local links in Markdown would embed paths from the build machine in the PDF.
    body = re.sub(r'<a href="[^"]+">(.*?)</a>', r'\1', body)
    for path in re.findall(r'<img [^>]*src="([^"]+)"', body):
        if not (ROOT / path).is_file():
            raise FileNotFoundError(path)
    body = body.replace("<td>accepted</td>", '<td class="frontier">accepted</td>')
    body = body.replace("<td>constraint-violating</td>", '<td class="violation">constraint-violating</td>')
    # Start a new printed page at each major group in the report.
    pages = re.split(r"(?=<h2>(?:3|5|6|8|10|12)\.|<h3>Architecture decision)", body)
    parts = []
    for page in pages:
        style = "results" if page.startswith(("<h2>5.", "<h2>6.")) else ""
        if page.startswith("<h2>3."):
            style = "baselines"
        parts.append(f'<section class="{style}">{page}</section>')
    html = (f'<!doctype html><html lang="en"><head><meta charset="utf-8">'
            f'<base href="{ROOT.as_uri()}/"><title>Project 2 | 16-bit adder optimization</title>'
            f'<style>{CSS}</style></head><body>{"".join(parts)}</body></html>')
    HTML(string=html).write_pdf(ROOT / "report.pdf")
    print("Wrote", ROOT / "report.pdf")


if __name__ == "__main__":
    main()
