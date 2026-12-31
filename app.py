# /// script
# requires-python = ">=3.13"
# dependencies = ["marimo", "networkx", "pynodewidget==0.2.3"]
#
# [tool.marimo.display]
# theme = "dark"
# ///

import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium", app_title="DAG to MMM", css_file="app.css")


@app.cell
def _():
    import html
    from base64 import b64encode

    import marimo as mo

    from canvas import Canvas, read_dag, standalone
    from export import check, export

    return Canvas, b64encode, check, export, html, mo, read_dag, standalone


@app.cell
def _(mo):
    mo.md("""
    # Draw your marketing DAG

    Add boxes from the left and name each one after its column in your data.
    Drag from the dot on a box's right edge to the dot on another box's left edge.
    To delete, click an arrow or box and press Backspace.
    """)
    return


@app.cell
def _(Canvas, mo):
    canvas = mo.ui.anywidget(
        Canvas(
            height="520px",
            boxes={
                "yearly seasonality": ("seasonality", 0, 150),
                "meta": ("channel", 300, 40),
                "tv": ("channel", 300, 260),
                "brand": ("mediator", 600, -60),
                "price": ("control", 600, 330),
                "sales": ("sales", 900, 110),
            },
            arrows=[
                ("yearly seasonality", "sales"),
                ("meta", "brand"), ("meta", "sales"), ("brand", "sales"),
                ("tv", "sales"), ("price", "sales"),
            ],
        )
    )
    canvas
    return (canvas,)


@app.cell
def _(mo):
    _path = mo.notebook_location() / "mediator.py"
    if hasattr(_path, "read_text"):
        mediator_source = _path.read_text(encoding="utf-8")
    else:
        from pyodide.http import open_url

        mediator_source = open_url(str(_path)).read()
    return (mediator_source,)


@app.cell
def _(
    b64encode,
    canvas,
    check,
    export,
    html,
    mediator_source,
    mo,
    read_dag,
    standalone,
):
    _kinds, _arrows, _problems, _waves = read_dag(canvas.value)
    _problems = _problems + check(_kinds, _arrows)
    if _problems:
        _items = "".join(f"<li>{html.escape(p)}</li>" for p in _problems)
        _view = mo.Html(f'<div class="problems"><strong>To fix</strong><ul>{_items}</ul></div>')
    else:
        _code = export(_kinds, _arrows, _waves)
        _file = b64encode(standalone(_code, _kinds, mediator_source).encode()).decode()
        _view = mo.vstack([
            mo.Html('<div class="ready"><strong>Your DAG works.</strong> The download adds data loading and any Mediator class it needs.</div>'),
            mo.Html(f'<a class="download" download="mmm.py" href="data:text/x-python;base64,{_file}">Download mmm.py</a>'),
            mo.md(f"```python\n{_code}\n```"),
        ])
    _view
    return


if __name__ == "__main__":
    app.run()
