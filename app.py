# /// script
# requires-python = ">=3.13"
# dependencies = ["anywidget", "marimo", "networkx", "pynodewidget==0.2.3"]
#
# [tool.marimo.display]
# theme = "dark"
# ///

import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium", app_title="DAG to MMM", css_file="app.css", html_head_file="loading.html")


@app.cell
def _():
    import html
    from base64 import b64encode

    import marimo as mo

    from canvas import Canvas, read_dag, selected_box, standalone
    from dag_text import DagText, ViewSwitch, from_text, place, to_text
    from export import check, export
    from priors import DEFAULTS, LIMITS, SURENESS, describe, describe_control, to_prior

    return (
        Canvas,
        DEFAULTS,
        DagText,
        LIMITS,
        SURENESS,
        ViewSwitch,
        b64encode,
        check,
        describe,
        describe_control,
        export,
        from_text,
        html,
        mo,
        place,
        read_dag,
        selected_box,
        standalone,
        to_prior,
        to_text,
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
def _(mo):
    get_dag, set_dag = mo.state({
        "boxes": {
            "yearly seasonality": ("seasonality", 0, 150),
            "meta": ("channel", 300, 40),
            "tv": ("channel", 300, 260),
            "brand": ("mediator", 600, -60),
            "price": ("control", 600, 330),
            "sales": ("sales", 900, 110),
        },
        "arrows": [
            ("yearly seasonality", "sales"),
            ("meta", "brand"), ("meta", "sales"), ("brand", "sales"),
            ("tv", "sales"), ("price", "sales"),
        ],
        "waves": 2,
    })
    return get_dag, set_dag


@app.cell
def _(Canvas, get_dag, mo):
    canvas = mo.ui.anywidget(Canvas(height="520px", **get_dag()))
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
def _(
    DEFAULTS,
    LIMITS,
    SURENESS,
    get_selected,
    html,
    mo,
    saved_priors,
    set_priors,
):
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
                    "effect": mo.ui.number(*LIMITS["effect"], step=0.01, value=_now["effect"], label="Expected effect of a 1-unit increase, in % of your highest sales"),
                    "effect_spread": mo.ui.number(*LIMITS["effect_spread"], step=0.01, value=_now["effect_spread"], label="Give or take, in % (one standard deviation)"),
                },
                on_change=_save,
            )
            _view = mo.vstack([_title, prior_form["effect"], prior_form["effect_spread"]])
        else:
            _fields = {
                "carryover": mo.ui.number(*LIMITS["carryover"], step=0.05, value=_now["carryover"], label="Carry-over: share lasting into the next period (0.05-0.9)"),
                "carryover_sure": mo.ui.dropdown(list(SURENESS), value=_now["carryover_sure"], label="How sure are you?"),
                "saturation": mo.ui.number(*LIMITS["saturation"], step=0.5, value=_now["saturation"], label="Saturation: higher means extra spend stops helping sooner (0.5-8)"),
                "saturation_sure": mo.ui.dropdown(list(SURENESS), value=_now["saturation_sure"], label="How sure are you?"),
            }
            if _direct:
                _fields["strength"] = mo.ui.number(*LIMITS["strength"], step=0.05, value=_now["strength"], label="Strength: how large the direct effect could be (0.05-3)")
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
def _(DagText, mo):
    text_panel = mo.ui.anywidget(DagText())
    last_sent = {"n": 0}
    get_result, set_result = mo.state(None)
    return get_result, last_sent, set_result, text_panel


@app.cell
def _(
    canvas,
    from_text,
    last_sent,
    place,
    saved_priors,
    set_dag,
    set_priors,
    text_panel,
):
    _sent = text_panel.value["sent"]
    if _sent["n"] != last_sent["n"]:
        last_sent["n"] = _sent["n"]
        _kinds, _arrows, _waves, _priors, _problems = from_text(_sent["text"])
        text_panel.widget.problems = _problems
        if not _problems:
            saved_priors.clear()
            saved_priors.update(_priors)
            set_priors(dict(saved_priors))
            set_dag({"boxes": place(_kinds, canvas.value), "arrows": _arrows, "waves": _waves})
            text_panel.widget.loaded += 1
    return


@app.cell
def _(
    canvas,
    check,
    export,
    get_priors,
    get_result,
    read_dag,
    set_result,
    text_panel,
    to_prior,
    to_text,
):
    _kinds, _arrows, _problems, _waves, _names = read_dag(canvas.value)
    _saved = {_names[k]: v for k, v in get_priors().items() if k in _names}
    _text = to_text(_kinds, _arrows, _waves, _saved)
    if _text != text_panel.widget.text:
        text_panel.widget.text = _text
        text_panel.widget.problems = []
    _problems = _problems + check(_kinds, _arrows)
    _code = None if _problems else export(_kinds, _arrows, _waves, {n: to_prior(v) for n, v in _saved.items()})
    _result = (_problems, _code, _kinds)
    if _result != get_result():
        set_result(_result)
    return


@app.cell
def _(get_result, html, mo):
    _view = None
    if get_result():
        _problems = get_result()[0]
        _items = "".join(f"<li>{html.escape(p)}</li>" for p in _problems)
        _view = mo.Html(
            f'<div class="problems"><strong>To fix</strong><ul>{_items}</ul></div>' if _problems
            else '<div class="ready"><strong>Your DAG works.</strong> The download adds data loading and any Mediator class it needs.</div>'
        )
    _view
    return


@app.cell
def _(ViewSwitch, mo):
    view_switch = mo.ui.anywidget(ViewSwitch())
    view_switch
    return (view_switch,)


@app.cell
def _(b64encode, get_result, mediator_source, mo, standalone, view_switch):
    _view = None
    if view_switch.value["view"] == "Model code" and get_result():
        _problems, _code, _kinds = get_result()
        if _problems:
            _view = mo.md("The code appears here once the points above are fixed.")
        else:
            _file = b64encode(standalone(_code, _kinds, mediator_source).encode()).decode()
            _view = mo.vstack([
                mo.Html(f'<a class="download" download="mmm.py" href="data:text/x-python;base64,{_file}">Download mmm.py</a>'),
                mo.md(f"```python\n{_code}\n```"),
            ])
    _view
    return


@app.cell
def _(text_panel, view_switch):
    text_panel if view_switch.value["view"] == "DAG as text" else None
    return


if __name__ == "__main__":
    app.run()
