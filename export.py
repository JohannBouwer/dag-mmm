import networkx as nx

ALLOWED = {
    ("channel", "sales"), ("channel", "mediator"), ("mediator", "sales"),
    ("control", "sales"), ("control", "channel"),
    ("seasonality", "sales"), ("seasonality", "channel"),
}


def check(nodes, edges):
    kind, graph = dict(nodes), nx.DiGraph(edges)
    problems = []
    if not nx.is_directed_acyclic_graph(graph):
        problems.append("The arrows form a loop.")
    if "channel" not in kind.values():
        problems.append("Add at least one channel.")
    for a, b in edges:
        if (kind[a], kind[b]) not in ALLOWED:
            problems.append(f"{a} -> {b}: a {kind[a]} can't point to a {kind[b]}.")
    for name, k in nodes.items():
        out = [kind[b] for a, b in edges if a == name]
        into = [kind[a] for a, b in edges if b == name]
        if k == "mediator" and not ("sales" in out and "channel" in into):
            problems.append(f"{name}: needs a channel before it and sales after it.")
        if k in ("control", "seasonality") and "channel" in out and "sales" not in out:
            problems.append(f"{name}: only drives a channel, so leave it out.")
        if k in ("channel", "control", "seasonality") and not out:
            problems.append(f"{name}: isn't connected to anything.")
    return problems


def export(nodes, edges, yearly_seasonality=2):
    problems = check(nodes, edges)
    if problems:
        raise ValueError("\n".join(problems))
    pick = lambda k: [n for n, v in nodes.items() if v == k]
    channels, controls, mediators = pick("channel"), pick("control"), pick("mediator")
    direct = [1.0 if (c, "sales") in edges else 0.001 for c in channels]
    lines = [
        "from pymc_extras.prior import Prior",
        "from pymc_marketing.mmm import MMM, GeometricAdstock, LogisticSaturation",
        "from mediator import Mediator", "",
        "saturation = LogisticSaturation(",
        f'    priors={{"beta": Prior("HalfNormal", sigma={direct}, dims="channel")}}',
        ")", "mmm = MMM(", '    date_column="date",',
        f"    channel_columns={channels},", f"    control_columns={controls or None},",
        '    target_column="sales",', "    adstock=GeometricAdstock(l_max=4),",
        "    saturation=saturation,",
    ]
    if "seasonality" in nodes.values():
        lines.append(f"    yearly_seasonality={yearly_seasonality},")
    lines.append(")")
    for m in mediators:
        parents = [a for a, b in edges if b == m]
        lines += [
            "mmm.add_mu_effect(", f'    Mediator(prefix="{m}", parents={parents},',
            f'             observed=list(df["{m}"] / df["{m}"].max()))', ")",
        ]
    drop = ["sales", *mediators]
    lines += [f'mmm.build_model(df.drop(columns={drop}), df["sales"])']
    return "\n".join(lines)
