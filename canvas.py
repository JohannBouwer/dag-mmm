import re
from itertools import count
from pathlib import Path

import pynodewidget
from pynodewidget import NodeFlowWidget
from pynodewidget.grid_layouts import create_custom_grid
from pynodewidget.models import (
    BaseHandle, CellLayout, GridCell, GridCoordinates, HeaderComponent, NumberField,
    TextField,
)

from export import word

COLORS = {
    "channel": "#38bdf8", "mediator": "#f5b041",
    "control": "#98a2ad", "seasonality": "#a5dcf7", "sales": "#e6e8eb",
}
FIXED_NAMES = {"seasonality": "yearly seasonality"}
LINE = "#aab4be"
ARROW = {
    "markerEnd": {"type": "arrowclosed", "color": LINE, "width": 16, "height": 16},
    "style": {"stroke": LINE, "strokeWidth": 2},
}
BASE_CSS = Path(pynodewidget.__file__).parent / "static" / "index.css"
CSS = """
:root, :host, .dark, [data-slot="sidebar-wrapper"] {
  --background: #1f2226; --foreground: #e6e8eb;
  --card: #2a2e33; --card-foreground: #e6e8eb;
  --popover: #2a2e33; --popover-foreground: #e6e8eb;
  --primary: #38bdf8; --primary-foreground: #15181b;
  --secondary: #343a40; --secondary-foreground: #e6e8eb;
  --muted: #343a40; --muted-foreground: #aab4be;
  --accent: #343a40; --accent-foreground: #e6e8eb;
  --destructive: #f5b041; --border: #434a52; --input: #434a52; --ring: #38bdf8;
  --sidebar: #25292d; --sidebar-foreground: #e6e8eb;
  --sidebar-primary: #38bdf8; --sidebar-primary-foreground: #15181b;
  --sidebar-accent: #343a40; --sidebar-accent-foreground: #e6e8eb;
  --sidebar-border: #434a52; --sidebar-ring: #38bdf8;
  --pynodeflow-handle-size: 16px;
  --pynodeflow-handle-bg: #1f2226; --pynodeflow-handle-hover-bg: #38bdf8;
  --pynodeflow-handle-border-color: #38bdf8;
}
[data-slot="sidebar-wrapper"], .react-flow {
  font-family: "IBM Plex Sans", sans-serif; color: #e6e8eb;
}
.react-flow {
  background: #1f2226;
  --xy-controls-button-background-color: #2a2e33;
  --xy-controls-button-background-color-hover: #343a40;
  --xy-controls-button-color: #e6e8eb;
  --xy-controls-button-color-hover: #38bdf8;
  --xy-controls-button-border-color: #434a52;
  --xy-attribution-background-color: transparent;
}
.react-flow__controls-button {
  background: #2a2e33 !important; color: #e6e8eb !important;
  border-color: #434a52 !important;
}
.react-flow__controls-button svg { fill: #e6e8eb !important; }
.react-flow__attribution { background: transparent !important; }
.react-flow__attribution a { color: #98a2ad !important; }
.react-flow__edge.selected .react-flow__edge-path { stroke: #38bdf8 !important; }
.react-flow__panel.top.right button:first-child { display: none; }
.component-text-field label, .component-number-field label { color: #aab4be; }
.component-text-field input, .component-number-field input { background: #1f2226; color: #e6e8eb; }
"""


def name_problem(name):
    if not re.fullmatch(r"\w[\w .-]*", name):
        return f"{name}: use only letters, numbers, spaces, and . - _"
    if name == "date" or name in FIXED_NAMES.values():
        return f"{name}: this name is reserved, pick another."


def free_spot(taken, columns, top, step):
    return next(
        (x, y) for y in count(top, step) for x in columns
        if all(abs(o["x"] - x) > 170 or abs(o["y"] - y) > 105 for o in taken)
    )


def _cell(name, row, col, component, span=1):
    return GridCell(
        id=name, components=[component],
        coordinates=GridCoordinates(row=row, col=col, col_span=span),
        layout=CellLayout(type="flex", direction="column", align="stretch", justify="center"),
    )


def _box(kind):
    title = HeaderComponent(id="title", label=FIXED_NAMES.get(kind, word(kind)), bgColor=COLORS[kind], textColor="#15181b")
    cells = [_cell("top", 1, 1, title, span=3)]
    if kind not in ("control", "seasonality"):
        cells.append(_cell("left", 2, 1, BaseHandle(id="in", handle_type="input")))
    field = (
        NumberField(id="waves", label="Detail (1-10)", value=2, min=1, max=10)
        if kind == "seasonality"
        else TextField(id="name", label="Column name", value="")
    )
    cells.append(_cell("field", 2, 2, field))
    if kind != "sales":
        cells.append(_cell("right", 2, 3, BaseHandle(id="out", handle_type="output")))
    return create_custom_grid(
        rows=["auto", "auto"], columns=["20px", "1fr", "20px"], cells=cells
    )


class Canvas(NodeFlowWidget):
    _css = BASE_CSS.read_text(encoding="utf-8") + CSS

    def __init__(self, boxes, arrows, waves=2, **kwargs):
        super().__init__(**kwargs)
        for kind in COLORS:
            self.add_node_type(type_name=kind, label=word(kind), grid_layout=_box(kind))
        self.observe(self._style_arrows, names="edges")
        self.observe(self._place_new_box, names="nodes")
        self.nodes = {
            name: {"id": name, "type": kind, "position": {"x": x, "y": y}, "data": {}}
            for name, (kind, x, y) in boxes.items()
        }
        self.node_values = {
            name: {"waves": waves} if kind == "seasonality" else {"name": name}
            for name, (kind, _, _) in boxes.items()
        }
        self.edges = [
            {"id": f"{a}-{b}", "source": a, "target": b,
             "sourceHandle": "out", "targetHandle": "in"}
            for a, b in arrows
        ]

    def _style_arrows(self, change):
        if any("markerEnd" not in e for e in change["new"]):
            self.edges = [{**e, **ARROW} for e in change["new"]]

    # pynodewidget drops every new box on the same spot.
    def _place_new_box(self, change):
        old, new = change["old"] or {}, change["new"]
        added = [key for key in new if key not in old]
        if not old or not added:
            return
        nodes = dict(new)
        for key in added:
            others = [n["position"] for k, n in nodes.items() if k != key]
            x, y = free_spot(others, (0, 300, 600, 900), top=370, step=110)
            nodes[key] = {**nodes[key], "position": {"x": x, "y": y}}
        self.nodes = nodes


def read_dag(state):
    values, names, kinds, problems = state["node_values"], {}, {}, []
    waves = 2
    for key, node in state["nodes"].items():
        kind = node["type"]
        name = FIXED_NAMES.get(kind) or values.get(key, {}).get("name", "").strip()
        if kind == "seasonality":
            waves = values.get(key, {}).get("waves", 2)
            if waves not in range(1, 11):
                problems.append(f"{name}: detail must be a whole number from 1 to 10.")
        if not name:
            problems.append(f"A {word(kind)} box needs a name.")
            name = f"unnamed {word(kind)}"
        elif kind not in FIXED_NAMES and name_problem(name):
            problems.append(name_problem(name))
        elif name in kinds and kind not in FIXED_NAMES:
            problems.append(f"{name}: two boxes share this name.")
        label, n = name, 2
        while label in kinds:
            label, n = f"{name} ({n})", n + 1
        names[key], kinds[label] = label, kind
    for kind in ("sales", "seasonality"):
        if list(kinds.values()).count(kind) > 1:
            problems.append(f"Keep only one {FIXED_NAMES.get(kind, word(kind))} box.")
    if "sales" not in kinds.values():
        problems.append("Add a target box.")
    arrows = [
        (names[e["source"]], names[e["target"]])
        for e in state["edges"] if e["source"] in names and e["target"] in names
    ]
    return kinds, arrows, problems, waves, names


def selected_box(state):
    picked = [key for key, node in state["nodes"].items() if node.get("selected")]
    if len(picked) != 1:
        return None
    kind = state["nodes"][picked[0]]["type"]
    if kind not in ("channel", "control"):
        return None
    kinds, arrows, *_, names = read_dag(state)
    name = names[picked[0]]
    target = next((n for n, k in kinds.items() if k == "sales"), "sales")
    return picked[0], name, kind, (name, target) in arrows, target


def standalone(code, kinds, mediator_source):
    columns = ", ".join(["date", *(n for n, k in kinds.items() if k != "seasonality")])
    code = code.replace("from mediator import Mediator\n", "")
    parts = [
        "import pandas as pd\n",
        mediator_source.strip() + "\n\n" if "mediator" in kinds.values() else "",
        f'# Columns needed: {columns}\ndf = pd.read_csv("data.csv", parse_dates=["date"])\n',
        code + "\n",
    ]
    return "\n".join(p for p in parts if p)
