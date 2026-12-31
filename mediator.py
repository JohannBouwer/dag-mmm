import numpy as np
import pymc.dims as pmd
from pymc_marketing.mmm.additive_effect import (
    IncrementalitySpec,
    MediatorSpec,
    MuEffect,
)


class Mediator(MuEffect):
    prefix: str
    parents: list[str]
    observed: list[float]

    def create_data(self, mmm):
        pmd.Data(f"{self.prefix}_observed", np.array(self.observed), dims=("date",))

    def create_effect(self, mmm):
        p = self.prefix
        level = pmd.HalfNormal(f"{p}_base", sigma=1)
        for parent in self.parents:
            i = mmm.channel_columns.index(parent)
            weight = pmd.HalfNormal(f"{parent}_to_{p}", sigma=1)
            level = level + weight * mmm.channel_data_scaled.isel(channel=i)
        level = pmd.Deterministic(f"{p}_level", level)
        noise = pmd.HalfNormal(f"{p}_sigma", sigma=0.3)
        pmd.Normal(
            f"{p}_likelihood",
            mu=level,
            sigma=noise,
            observed=mmm.model[f"{p}_observed"],
        )
        to_sales = pmd.HalfNormal(f"{p}_to_sales", sigma=1)
        return pmd.Deterministic(f"{p}_effect_contribution", to_sales * level)

    def set_data(self, mmm, model, X):
        pass

    def incrementality_spec(self):
        node = MediatorSpec(name=self.prefix, variable=f"{self.prefix}_level")
        return IncrementalitySpec(role="mediator", mediators=(node,))
