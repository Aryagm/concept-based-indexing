#!/usr/bin/env python3
"""Convert article.md to article.pdf with embedded chart images."""

import re
from pathlib import Path
import markdown

md_text = Path("article.md").read_text()

# Convert image references to absolute file:// URLs for weasyprint
charts_dir = Path("article_charts").resolve()
md_text = re.sub(
    r"!\[([^\]]*)\]\(article_charts/([^)]+)\)",
    lambda m: f"![{m.group(1)}](file://{charts_dir / m.group(2)})",
    md_text,
)

html_body = markdown.markdown(md_text, extensions=["tables", "fenced_code", "codehilite"])

html = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
  @page {{
    size: A4;
    margin: 2cm 2cm 2.5cm 2cm;

    @bottom-center {{
      content: counter(page);
      font-size: 9pt;
      color: #999;
    }}
  }}

  body {{
    font-family: -apple-system, "Helvetica Neue", Helvetica, Arial, sans-serif;
    font-size: 10.5pt;
    line-height: 1.55;
    color: #1a1a1a;
  }}

  h1 {{
    font-size: 22pt;
    margin-top: 0;
    margin-bottom: 0.2em;
    color: #111;
    line-height: 1.2;
  }}

  h2 {{
    font-size: 15pt;
    margin-top: 1.8em;
    margin-bottom: 0.4em;
    color: #222;
    border-bottom: 1.5px solid #e0e0e0;
    padding-bottom: 0.15em;
  }}

  h3 {{
    font-size: 12pt;
    margin-top: 1.3em;
    margin-bottom: 0.3em;
    color: #333;
  }}

  p {{
    margin: 0.5em 0;
  }}

  hr {{
    border: none;
    border-top: 1px solid #ddd;
    margin: 1.5em 0;
  }}

  img {{
    max-width: 100%;
    height: auto;
    display: block;
    margin: 1em auto;
  }}

  table {{
    border-collapse: collapse;
    width: 100%;
    margin: 0.8em 0;
    font-size: 9.5pt;
  }}

  th, td {{
    border: 1px solid #d0d0d0;
    padding: 5px 8px;
    text-align: left;
  }}

  th {{
    background: #f5f5f5;
    font-weight: 600;
    font-size: 9pt;
  }}

  tr:nth-child(even) {{
    background: #fafafa;
  }}

  code {{
    font-family: "SF Mono", "Menlo", "Monaco", monospace;
    font-size: 9pt;
    background: #f4f4f4;
    padding: 1px 3px;
    border-radius: 3px;
  }}

  pre {{
    background: #f4f4f4;
    padding: 10px 14px;
    border-radius: 4px;
    font-size: 8.5pt;
    line-height: 1.35;
    overflow: hidden;
    white-space: pre-wrap;
    word-wrap: break-word;
  }}

  pre code {{
    background: none;
    padding: 0;
  }}

  strong {{
    color: #111;
  }}

  blockquote {{
    border-left: 3px solid #ccc;
    margin: 0.8em 0;
    padding: 0.2em 0.8em;
    color: #555;
  }}

  em {{
    color: #444;
  }}
</style>
</head>
<body>
{html_body}
</body>
</html>"""

Path("article.html").write_text(html)

# Convert to PDF using weasyprint CLI
import subprocess
result = subprocess.run(
    ["weasyprint", "article.html", "article.pdf"],
    capture_output=True, text=True,
)
if result.returncode != 0:
    print(f"weasyprint error: {result.stderr}")
    raise SystemExit(1)

Path("article.html").unlink()
print(f"Generated article.pdf ({Path('article.pdf').stat().st_size // 1024}KB)")
