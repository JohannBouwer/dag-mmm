import re

import anywidget
import traitlets

from canvas import FIXED_NAMES, free_spot, name_problem, read_dag
from export import word
from priors import DEFAULTS, LIMITS, SURENESS, with_defaults

LISTS = {"target": "sales", "channels": "channel", "mediators": "mediator", "controls": "control"}
SEASON = FIXED_NAMES["seasonality"]
SETTINGS = {
    "channel": {"strength": "strength", "carry-over": "carryover", "saturation": "saturation"},
    "control": {"effect": "effect", "give or take": "effect_spread"},
}
COLUMN = {"seasonality": 0, "channel": 300, "mediator": 600, "control": 600, "sales": 900}
AI_NOTE = f"""\
Help me edit the marketing DAG below. It becomes a marketing mix model of the target, such as sales or revenue.

Format:
- "target:" names the one column the model explains.
- "channels:", "mediators:" and "controls:" list the boxes, separated by commas. Each name is a column in my data, so keep names I already have. Use only letters, numbers, spaces, and . - _
- "{SEASON}: 2" adds yearly seasonality. The number is its detail, 1 to 10. Leave the line out for none.
- "a -> b" is an arrow, one per line.
- "priors for NAME:" is optional. Leave it out to use the defaults.
  - Channels: strength (0.05 to 3), carry-over (0.05 to 0.9), saturation (0.5 to 8). Carry-over and saturation can end in (not very sure), (fairly sure) or (very sure). Example: priors for tv: strength = 0.5, carry-over = 0.6 (very sure), saturation = 1.5
  - Controls: effect and give or take, both in % of the highest target value for a 1-unit increase. Example: priors for price: effect = -5, give or take = 2

Rules:
- Channels point to mediators or the target. Mediators point only to the target, and need a channel pointing to them.
- Controls and {SEASON} point to the target. They can also point to channels they drive, but only if they point to the target too.
- No loops, and no unconnected boxes.

Change only what I ask for, and don't make up priors. If my request is unclear, ask me first. Otherwise reply with the complete DAG in one code block, in the same format.
"""


def _settings(kind, saved):
    parts, now = [], with_defaults(saved)
    for label, key in SETTINGS.get(kind, {}).items():
        sure = now.get(f"{key}_sure")
        if now[key] != DEFAULTS[key] or sure != DEFAULTS.get(f"{key}_sure"):
            parts.append(f"{label} = {now[key]:g}" + (f" ({sure.lower()} sure)" if sure else ""))
    return ", ".join(parts)


def to_text(kinds, arrows, waves, priors):
    clean = {n: re.sub(r"[,:>\s]+", " ", n) for n in kinds}
    lines = []
    for label, kind in LISTS.items():
        names = [clean[n] for n, k in kinds.items() if k == kind]
        if names:
            lines.append(f"{label}: {', '.join(names)}")
    if "seasonality" in kinds.values():
        lines.append(f"{SEASON}: {waves}")
    if arrows:
        lines += ["", *(f"{clean[a]} -> {clean[b]}" for a, b in arrows)]
    settings = {n: _settings(k, priors.get(n, {})) for n, k in kinds.items()}
    if any(settings.values()):
        lines += ["", *(f"priors for {clean[n]}: {s}" for n, s in settings.items() if s)]
    return "\n".join(lines)


def _read_settings(name, kind, text):
    saved, problems = {}, []
    labels = SETTINGS.get(kind, {})
    for part in filter(None, (p.strip() for p in text.split(","))):
        match = re.fullmatch(
            r"([a-z][a-z -]*?)\s*=\s*([+-]?(?:\d+\.?\d*|\.\d+))\s*%?\s*(?:\((not very|fairly|very) sure\))?",
            part, re.IGNORECASE,
        )
        key = labels.get(match[1].lower()) if match else None
        if not key:
            problems.append(f'Priors for {name}: can\'t read "{part}". Use {", ".join(f"{k} = number" for k in labels)}.')
            continue
        low, high = LIMITS[key]
        value = float(match[2])
        if not low <= value <= high:
            problems.append(f"Priors for {name}: {match[1].lower()} must be from {low:g} to {high:g}.")
        saved[key] = value
        if match[3]:
            if f"{key}_sure" in DEFAULTS:
                saved[f"{key}_sure"] = next(s for s in SURENESS if s.lower() == match[3].lower())
            else:
                problems.append(f'Priors for {name}: {match[1].lower()} doesn\'t take "({match[3]} sure)".')
    return saved, problems


def from_text(text):
    kinds, arrows, waves, priors, problems = {}, [], 2, {}, []
    arrow_lines, prior_lines = [], []
    blocks = re.findall(r"^\s*```[^\n]*\n(.*?)^\s*```", text, re.DOTALL | re.MULTILINE)
    text = blocks[-1] if blocks else text
    for line in (raw.strip() for raw in text.splitlines()):
        if not line or line.startswith(("```", "#")):
            continue
        head, colon, rest = (p.strip() for p in line.partition(":"))
        label = head.lower()
        if "->" in line or "→" in line:
            arrow_lines.append(line)
        elif colon and label in LISTS:
            for name in filter(None, (n.strip() for n in rest.split(","))):
                if name in kinds:
                    problems.append(f"{name}: listed twice.")
                elif name_problem(name):
                    problems.append(name_problem(name))
                else:
                    kinds[name] = LISTS[label]
        elif colon and label == SEASON:
            kinds[SEASON] = "seasonality"
            if rest.isdecimal() and 1 <= int(rest) <= 10:
                waves = int(rest)
            else:
                problems.append(f"{SEASON}: detail must be a whole number from 1 to 10.")
        elif colon and label.startswith("priors for "):
            prior_lines.append((head[len("priors for "):].strip(), rest))
        else:
            problems.append(f'Can\'t read this line: "{line[:80]}"')
    if not kinds and not problems:
        problems.append("There is no DAG in this text.")
    targets = [n for n, k in kinds.items() if k == "sales"]
    if len(targets) > 1:
        problems.append(f"Keep only one target: {', '.join(targets)}.")
    elif not targets and "sales" in kinds:
        problems.append('Add a line with the target, like "target: revenue".')
    elif not targets:
        kinds["sales"] = "sales"
    if problems:
        return kinds, arrows, waves, priors, problems

    missing = []
    for line in arrow_lines:
        steps = [s.strip() for s in re.split(r"->|→", line)]
        unknown = [s for s in steps if s not in kinds]
        if unknown:
            missing += unknown
            continue
        for a, b in zip(steps, steps[1:]):
            # These boxes have no dot on that side, so the canvas couldn't show the arrow.
            if kinds[a] == "sales" or kinds[b] in ("control", "seasonality"):
                problems.append(f"{a} -> {b}: a {word(kinds[a])} can't point to a {word(kinds[b])}.")
            elif (a, b) not in arrows:
                arrows.append((a, b))
    for name, rest in prior_lines:
        if name not in kinds:
            missing.append(name)
        elif kinds[name] not in SETTINGS:
            problems.append(f"{name}: only channels and controls have priors.")
        else:
            priors[name], found = _read_settings(name, kinds[name], rest)
            problems += found
    for name in dict.fromkeys(missing):
        problems.append(
            f"{name}: used, but not listed as a target, channel, mediator or control." if name else "An arrow is missing a name."
        )
    return kinds, arrows, waves, priors, problems


def place(kinds, state):
    old_kinds, *_, names = read_dag(state)
    spots = {
        name: state["nodes"][key]["position"] for key, name in names.items()
        if name in kinds and kinds[name] == old_kinds[name]
    }
    target = next(n for n, k in kinds.items() if k == "sales")
    for key, name in names.items():
        if old_kinds[name] == "sales":
            spots.setdefault(target, state["nodes"][key]["position"])
    for name, kind in kinds.items():
        if name not in spots:
            x, y = free_spot(spots.values(), (COLUMN[kind],), top=40, step=35)
            spots[name] = {"x": x, "y": y}
    return {n: (k, spots[n]["x"], spots[n]["y"]) for n, k in kinds.items()}


class DagText(anywidget.AnyWidget):
    text = traitlets.Unicode("").tag(sync=True)
    note = traitlets.Unicode(AI_NOTE).tag(sync=True)
    problems = traitlets.List(traitlets.Unicode()).tag(sync=True)
    sent = traitlets.Dict({"n": 0, "text": ""}).tag(sync=True)
    loaded = traitlets.Int(0).tag(sync=True)

    _esm = """
    let draft = {};
    export default { render({ model, el }) {
      const make = (tag, cls, text = "") => {
        const e = document.createElement(tag); e.className = cls; e.textContent = text; return e;
      };
      const root = make("div", "dag-text");
      const hint = make("p", "hint", "This is the DAG above, written out. Edit it here, or copy it into an AI chat, say what to change, and paste the reply back.");
      const area = make("textarea", ""); area.spellcheck = false; area.setAttribute("aria-label", "DAG as text");
      const problems = make("ul", "errors"); problems.setAttribute("role", "alert");
      const row = make("div", "row");
      const update = make("button", "main", "Update DAG"), copy = make("button", "", "Copy for AI");
      row.append(update, copy); root.append(hint, area, problems, row); el.append(root);

      const size = () => { area.rows = Math.max(8, area.value.split("\\n").length + 1); };
      const refresh = () => { size(); update.disabled = area.value.trim() === model.get("text").trim(); };
      const reset = () => { draft = {}; area.value = model.get("text"); refresh(); };
      const showProblems = () => problems.replaceChildren(...model.get("problems").map(p => make("li", "", p)));
      const send = () => {
        if (update.disabled) return;
        model.set("sent", { n: Date.now(), text: area.value }); model.save_changes();
      };
      update.onclick = send;
      area.oninput = () => { draft = { base: model.get("text"), value: area.value }; refresh(); };
      area.onkeydown = e => { e.stopPropagation(); if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) send(); };
      copy.onclick = async () => {
        const full = `${model.get("note")}\\nCurrent DAG:\\n\\`\\`\\`\\n${area.value.trim()}\\n\\`\\`\\`\\n\\nMy change: `;
        try { await navigator.clipboard.writeText(full); copy.textContent = "Copied"; }
        catch { copy.textContent = "Copy blocked by browser"; }
        setTimeout(() => { copy.textContent = "Copy for AI"; }, 1800);
      };
      model.on("change:text", reset); model.on("change:loaded", reset); model.on("change:problems", showProblems);
      area.value = draft.base === model.get("text") ? draft.value : model.get("text");
      refresh(); showProblems();
      return () => { model.off("change:text", reset); model.off("change:loaded", reset); model.off("change:problems", showProblems); };
    } };
    """
    _css = """
    .dag-text { font-family: "IBM Plex Sans", sans-serif; color: #e6e8eb; }
    .dag-text .hint { margin: 4px 0 10px; color: #aab4be; }
    .dag-text textarea {
      display: block; width: 100%; box-sizing: border-box; padding: 12px 14px; resize: vertical;
      background: #2a2e33; color: #e6e8eb; border: 1px solid #434a52; border-radius: 6px;
      font: 14px/1.6 ui-monospace, Consolas, monospace;
    }
    .dag-text textarea:focus { outline: none; border-color: #38bdf8; }
    .dag-text .errors { margin: 10px 0 0; padding-left: 20px; list-style: disc; color: #f5b041; }
    .dag-text .errors:empty { display: none; }
    .dag-text .row { display: flex; gap: 10px; margin-top: 12px; }
    .dag-text button {
      padding: 8px 18px; border-radius: 6px; font: 600 15px "IBM Plex Sans", sans-serif; cursor: pointer;
      background: transparent; color: #38bdf8; border: 1px solid #38bdf8;
    }
    .dag-text button:hover { background: #343a40; }
    .dag-text button.main { background: #38bdf8; color: #15181b; }
    .dag-text button.main:hover { background: #7dd3fc; }
    .dag-text button:disabled { opacity: .4; cursor: default; }
    """


class ViewSwitch(anywidget.AnyWidget):
    view = traitlets.Unicode("Model code").tag(sync=True)

    _esm = """
    export default { render({ model, el }) {
      const root = document.createElement("div"); root.className = "view-switch";
      const show = () => { for (const b of root.children) b.setAttribute("aria-pressed", b.textContent === model.get("view")); };
      for (const name of ["Model code", "DAG as text"]) {
        const b = document.createElement("button"); b.textContent = name;
        b.onclick = () => { model.set("view", name); model.save_changes(); show(); };
        root.append(b);
      }
      show(); el.append(root);
    } };
    """
    _css = """
    .view-switch { display: flex; gap: 22px; border-bottom: 1px solid #434a52; }
    .view-switch button {
      padding: 8px 2px; margin-bottom: -1px; cursor: pointer; background: none; border: 0;
      border-bottom: 2px solid transparent; color: #aab4be; font: 600 16px "IBM Plex Sans", sans-serif;
    }
    .view-switch button:hover { color: #e6e8eb; }
    .view-switch button[aria-pressed="true"] { color: #38bdf8; border-color: #38bdf8; }
    """
