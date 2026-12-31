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

    from canvas import Canvas, read_dag, selected_box, standalone
    from export import check, export
    from priors import DEFAULTS, SURENESS, describe, describe_control, to_prior

    return (
        Canvas,
        DEFAULTS,
        SURENESS,
        b64encode,
        check,
        describe,
        describe_control,
        export,
        html,
        mo,
        read_dag,
        selected_box,
        standalone,
        to_prior,
    )


@app.cell
def _(mo):
    mo.md("""
    # Draw your marketing DAG

    Add boxes from the left and name each one after its column in your data.
    Drag from the dot on a box's right edge to the dot on another box's left edge.
    To delete, click an arrow or box and press Backspace.
    Click the title of a channel or control to set its priors.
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
    saved_priors = {}
    get_priors, set_priors = mo.state({})
    get_selected, set_selected = mo.state(None)
    return get_priors, get_selected, saved_priors, set_priors, set_selected


@app.cell
def _(canvas, get_selected, selected_box, set_selected):
    _selected = selected_box(canvas.value)
    if _selected != get_selected():
        set_selected(_selected)
    return


@app.cell
def _(DEFAULTS, SURENESS, get_selected, html, mo, saved_priors, set_priors):
    selected = get_selected()
    prior_form = mo.ui.dictionary({})
    _view = None
    if selected:
        _key, _name, _kind, _direct = selected
        _saved = saved_priors.get(_key, {})
        _now = {**DEFAULTS, **{k: v for k, v in _saved.items() if v is not None}}

        def _save(value):
            saved_priors[_key] = {**saved_priors.get(_key, {}), **value}
            set_priors(dict(saved_priors))

        _title = mo.Html(f'<div class="priors"><strong>Priors for {html.escape(_name)}</strong></div>')
        if _kind == "control":
            prior_form = mo.ui.dictionary(
                {
                    "effect": mo.ui.number(-1000, 1000, step=0.01, value=_now["effect"], label="Expected effect of a 1-unit increase, in % of your highest sales"),
                    "effect_spread": mo.ui.number(0.01, 1000, step=0.01, value=_now["effect_spread"], label="Give or take, in % (one standard deviation)"),
                },
                on_change=_save,
            )
            _view = mo.vstack([_title, prior_form["effect"], prior_form["effect_spread"]])
        else:
            _fields = {
                "carryover": mo.ui.number(0.05, 0.9, step=0.05, value=_now["carryover"], label="Carry-over: share lasting into the next period (0.05-0.9)"),
                "carryover_sure": mo.ui.dropdown(list(SURENESS), value=_now["carryover_sure"], label="How sure are you?"),
                "saturation": mo.ui.number(0.5, 8, step=0.5, value=_now["saturation"], label="Saturation: higher means extra spend stops helping sooner (0.5-8)"),
                "saturation_sure": mo.ui.dropdown(list(SURENESS), value=_now["saturation_sure"], label="How sure are you?"),
            }
            if _direct:
                _fields["strength"] = mo.ui.number(0.05, 3, step=0.05, value=_now["strength"], label="Strength: how large the direct effect could be (0.05-3)")
            prior_form = mo.ui.dictionary(_fields, on_change=_save)
            _strength = (
                prior_form["strength"] if _direct
                else mo.md("Strength is fixed near zero, because this channel has no arrow to sales.")
            )
            _view = mo.vstack([
                _title,
                _strength,
                mo.hstack([prior_form["carryover"], prior_form["carryover_sure"]], justify="start", gap=2),
                mo.hstack([prior_form["saturation"], prior_form["saturation_sure"]], justify="start", gap=2),
            ])
    _view
    return prior_form, selected


@app.cell
def _(describe, describe_control, mo, prior_form, selected):
    _text = None
    if selected and selected[2] == "control":
        _text = mo.md(describe_control(prior_form.value, selected[1]))
    elif selected:
        _text = mo.md(describe(prior_form.value, selected[3]))
    _text
    return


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
    get_priors,
    html,
    mediator_source,
    mo,
    read_dag,
    standalone,
    to_prior,
):
    _kinds, _arrows, _problems, _waves, _names = read_dag(canvas.value)
    _problems = _problems + check(_kinds, _arrows)
    if _problems:
        _items = "".join(f"<li>{html.escape(p)}</li>" for p in _problems)
        _view = mo.Html(f'<div class="problems"><strong>To fix</strong><ul>{_items}</ul></div>')
    else:
        _priors = {_names[k]: to_prior(v) for k, v in get_priors().items() if k in _names}
        _code = export(_kinds, _arrows, _waves, _priors)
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
