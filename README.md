# dag-mmm

A small side project: draw a marketing DAG, get the [pymc-marketing](https://github.com/pymc-labs/pymc-marketing) MMM code for it.

Add channels, mediators, controls and yearly seasonality, then drag arrows between them. Click a channel or control to set its priors. You can also edit the DAG as plain text, which is handy for pasting into a chatbot.

The app only writes the code. You fit the model yourself, on your own data.

## Run it

Needs [uv](https://docs.astral.sh/uv/).

```
uv sync
uv run marimo run app.py --no-sandbox
```

Built with [marimo](https://marimo.io) and [pynodewidget](https://pypi.org/project/pynodewidget/). Exported code is written for pymc-marketing 1.6.1.
