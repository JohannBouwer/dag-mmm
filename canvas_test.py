import marimo

app = marimo.App()


@app.cell
def _():
    import marimo as mo
    from pynodewidget import NodeFlowWidget
    from pynodewidget.grid_layouts import create_three_column_grid
    from pynodewidget.models import BaseHandle, HeaderComponent

    return BaseHandle, HeaderComponent, NodeFlowWidget, create_three_column_grid, mo


@app.cell
def _(BaseHandle, HeaderComponent, NodeFlowWidget, create_three_column_grid, mo):
    flow = NodeFlowWidget(height="400px")
    for _name in ("meta", "brand", "sales"):
        flow.add_node_type(
            type_name=_name,
            label=_name,
            grid_layout=create_three_column_grid(
                left_components=[BaseHandle(id="in", handle_type="input")],
                center_components=[HeaderComponent(id="title", label=_name)],
                right_components=[BaseHandle(id="out", handle_type="output")],
            ),
        )
    flow.nodes = {
        _n: {"id": _n, "type": _n, "position": {"x": _x, "y": _y}, "data": {}}
        for _n, _x, _y in (("meta", 0, 0), ("brand", 300, 150), ("sales", 600, 0))
    }
    flow.edges = [
        {"id": "start", "source": "meta", "target": "sales",
         "sourceHandle": "out", "targetHandle": "in"}
    ]
    canvas = mo.ui.anywidget(flow)
    canvas
    return (canvas,)


@app.cell
def _(canvas, mo):
    _arrows = [f"{e['source']} -> {e['target']}" for e in canvas.value["edges"]]
    mo.md(f"**Python sees {len(_arrows)} arrow(s):** {', '.join(_arrows) or 'none'}")
    return


if __name__ == "__main__":
    app.run()
