import math
import random

SURENESS = {"Not very": (4, 3), "Fairly": (10, 10), "Very": (30, 30)}
DEFAULTS = {
    "strength": 1.0,
    "carryover": 0.25, "carryover_sure": "Not very",
    "saturation": 3.0, "saturation_sure": "Not very",
    "effect": 0.0, "effect_spread": 200.0,
}
LIMITS = {
    "strength": (0.05, 3), "carryover": (0.05, 0.9), "saturation": (0.5, 8),
    "effect": (-1000, 1000), "effect_spread": (0.01, 1000),
}


def with_defaults(settings):
    return {**DEFAULTS, **{k: v for k, v in settings.items() if v is not None}}


def to_prior(settings):
    s = with_defaults(settings)
    mean = s["carryover"]
    # Keep both Beta parameters at 1 or more, so the prior never piles up at 0 or 1.
    weight = max(SURENESS[s["carryover_sure"]][0], 1 / min(mean, 1 - mean))
    shape = SURENESS[s["saturation_sure"]][1]
    return {
        "beta": round(float(s["strength"]), 3),
        "alpha": (round(mean * weight, 3), round((1 - mean) * weight, 3)),
        "lam": (float(shape), round(shape / s["saturation"], 3)),
        "gamma": (round(s["effect"] / 100, 6), round(s["effect_spread"] / 100, 6)),
    }


def describe_control(settings, name, target):
    mean, spread = to_prior(settings)["gamma"]
    low, high = (100 * (mean + z * spread) for z in (-1.645, 1.645))
    return (
        "What this prior says, with 90% probability:\n\n"
        f"- When {name} goes up by 1, the change in {target} is {low:+.4g}% to {high:+.4g}% of your highest {target}."
    )


def describe(settings, direct, target):
    prior, rng = to_prior(settings), random.Random(0)

    def span(draw):
        draws = sorted(draw() for _ in range(4000))
        return draws[200], draws[3800]

    a, b = prior["alpha"]
    shape, rate = prior["lam"]
    lines = []
    if direct:
        low, high = span(lambda: abs(rng.gauss(0, prior["beta"])))
        lines.append(f"**Strength:** at full saturation, the direct effect is between {low:.0%} and {high:.0%} of your highest {target}.")
    low, high = span(lambda: rng.betavariate(a, b))
    lines.append(f"**Carry-over:** {low:.0%} to {high:.0%} of the effect lasts into the next period.")
    low, high = span(lambda: math.tanh(rng.gammavariate(shape, 1 / rate) / 2))
    lines.append(f"**Saturation:** at your highest spend, the channel reaches {low:.0%} to {high:.0%} of its maximum effect.")
    return "What these priors say, with 90% probability:\n\n" + "\n".join(f"- {line}" for line in lines)
