import networkx as nx

ALLOWED = {
    ("channel", "sales"), ("channel", "mediator"), ("mediator", "sales"),
    ("control", "sales"), ("control", "channel"),
    ("seasonality", "sales"), ("seasonality", "channel"),
}



def word(kind):
    return "target" if kind == "sales" else kind


def check(nodes, edges):
    kind, graph = dict(nodes), nx.DiGraph(edges)
    problems = []
    if not nx.is_directed_acyclic_graph(graph):
        problems.append("The arrows form a loop.")
    if "channel" not in kind.values():
        problems.append("Add at least one channel.")
    for a, b in edges:
        if (kind[a], kind[b]) not in ALLOWED:
            problems.append(f"{a} -> {b}: a {word(kind[a])} can't point to a {word(kind[b])}.")
    for name, k in nodes.items():
        out = [kind[b] for a, b in edges if a == name]
        into = [kind[a] for a, b in edges if b == name]
        if k == "mediator" and not ("sales" in out and "channel" in into):
            problems.append(f"{name}: needs a channel before it and the target after it.")
        if k in ("control", "seasonality") and "channel" in out and "sales" not in out:
            problems.append(f"{name}: only drives a channel, so leave it out.")
        if k in ("channel", "control", "seasonality") and not out:
            problems.append(f"{name}: isn't connected to anything.")
    return problems


def export(nodes, edges, yearly_seasonality=2, priors=None):
    problems = check(nodes, edges)
    if problems:
        raise ValueError("\n".join(problems))
    pick = lambda k: [n for n, v in nodes.items() if v == k]
    channels, controls, mediators = pick("channel"), pick("control"), pick("mediator")
    target = pick("sales")[0]
    default = {"beta": 1.0, "alpha": (1.0, 3.0), "lam": (3.0, 1.0)}
    gammas = [(priors or {}).get(c, {}).get("gamma", (0.0, 2.0)) for c in controls]
    chosen = [{**default, **(priors or {}).get(c, {})} for c in channels]
    direct = [
        p["beta"] if (c, target) in edges else 0.001 for c, p in zip(channels, chosen)
    ]

    def per_channel(name, family):
        if all(p[name] == default[name] for p in chosen):
            return None
        a, b = ([p[name][i] for p in chosen] for i in (0, 1))
        return f'"{name}": Prior("{family}", alpha={a}, beta={b}, dims="channel")'

    lam, alpha = per_channel("lam", "Gamma"), per_channel("alpha", "Beta")
    beta = f'"beta": Prior("HalfNormal", sigma={direct}, dims="channel")'
    saturation = (
        ["    priors={", f"        {beta},", f"        {lam},", "    }"]
        if lam else [f"    priors={{{beta}}}"]
    )
    adstock = (
        ["    adstock=GeometricAdstock(", "        l_max=4,",
         f"        priors={{{alpha}}},", "    ),"]
        if alpha else ["    adstock=GeometricAdstock(l_max=4),"]
    )
    lines = [
        "from pymc_extras.prior import Prior",
        "from pymc_marketing.mmm import MMM, GeometricAdstock, LogisticSaturation",
        *(["from mediator import Mediator"] if mediators else []), "",
        "saturation = LogisticSaturation(", *saturation,
        ")", "mmm = MMM(", '    date_column="date",',
        f"    channel_columns={channels},", f"    control_columns={controls or None},",
        f'    target_column="{target}",', *adstock,
        "    saturation=saturation,",
    ]
    if "seasonality" in nodes.values():
        lines.append(f"    yearly_seasonality={yearly_seasonality},")
    if any(g != (0.0, 2.0) for g in gammas):
        mu, sigma = ([g[i] for g in gammas] for i in (0, 1))
        lines += [
            "    model_config={",
            f'        "gamma_control": Prior("Normal", mu={mu}, sigma={sigma}, dims="control"),',
            "    },",
        ]
    lines.append(")")
    for m in mediators:
        parents = [a for a, b in edges if b == m]
        lines += [
            "mmm.add_mu_effect(", f'    Mediator(prefix="{m}", parents={parents},',
            f'             observed=list(df["{m}"] / df["{m}"].max()))', ")",
        ]
    drop = [target, *mediators]
    lines += [f'mmm.build_model(df.drop(columns={drop}), df["{target}"])']
    return "\n".join(lines)
