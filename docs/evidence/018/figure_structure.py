"""Print the STRUCTURE of the figures of an executed dashboard notebook (spec 018, T005/T019).

Run from the repository root with the stack in remote-db mode:

    docker compose -f compose.yaml -f compose.remote-db.yaml --profile notebook \
        exec -T jupyter python -I - < docs/evidence/018/figure_structure.py

Executes /notebooks/02-dashboard.ipynb in memory (or env CHECK_NOTEBOOK) and prints, per view
tag, trace types, axis titles, annotation texts with digits masked, layout keys and the number
of traces. Values (which change with the live data) are left out, so two runs can be compared
with diff. Nothing is written to disk.
"""

import json
import os
import re

import nbformat
from nbclient import NotebookClient

os.chdir("/notebooks")
nb = nbformat.read(os.environ.get("CHECK_NOTEBOOK", "02-dashboard.ipynb"), as_version=4)
NotebookClient(nb, timeout=300, kernel_name="python3").execute()

PLOTLY_JSON = re.compile(r'Plotly\.newPlot\(\s*"[^"]*",\s*(\{.*?\}|\[.*?\])\s*,\s*(\{.*?\})\s*[,)]', re.S)


def mask(text):
    return re.sub(r"\d+([.,]\d+)?", "#", text or "")


def figures(output):
    data = output.get("data", {})
    if "application/vnd.plotly.v1+json" in data:
        yield data["application/vnd.plotly.v1+json"]
    html = data.get("text/html")
    if html:
        for m in re.finditer(r"Plotly\.newPlot\(\s*['\"][^'\"]+['\"]\s*,\s*", html):
            decoder = json.JSONDecoder()
            start = m.end()
            traces, end = decoder.raw_decode(html[start:])
            rest = html[start + end:].lstrip(", \n")
            layout, _ = decoder.raw_decode(rest)
            yield {"data": traces, "layout": layout}


for index, cell in enumerate(nb.cells):
    tags = cell.get("metadata", {}).get("tags", [])
    for output in cell.get("outputs", []):
        for fig in figures(output):
            layout = fig.get("layout", {})
            print(f"== cell {index} tags={tags}")
            print("  traces:", [
                (t.get("type"), (t.get("gauge") or {}).get("shape"), t.get("orientation"), t.get("mode"))
                for t in fig.get("data", [])
            ])
            print("  annotations:", sorted(mask(a.get("text")) for a in layout.get("annotations", [])))
            for key in sorted(k for k in layout if re.match(r"[xy]axis\d*$", k)):
                axis = layout[key]
                title = axis.get("title")
                title = title.get("text") if isinstance(title, dict) else title
                print(f"  {key}: title={mask(title)!r} type={axis.get('type')} autorange={axis.get('autorange')}")
            print("  layout keys:", sorted(layout))
            print("  barmode:", layout.get("barmode"), "showlegend:", layout.get("showlegend"))
