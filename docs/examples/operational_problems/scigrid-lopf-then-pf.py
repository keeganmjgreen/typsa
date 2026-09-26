# ---
# jupyter:
#   jupytext:
#     text_representation:
#       extension: .py
#       format_name: percent
#       format_version: '1.3'
#       jupytext_version: 1.19.1
#   kernelspec:
#     display_name: ''
#     language: python
#     name: ''
# ---

# %% [markdown]
# # SciGRID Network
#
# *Adapted from: [PyPSA Examples &ndash; SciGRID Network](https://docs.pypsa.org/latest/examples/scigrid-lopf-then-pf/)*

# %%
import datetime as dt
from typing import cast

import numpy as np
import pandas as pd
import pypsa

import typsa
from typsa.components import SimpleGenerator, SimpleStorageUnit
from typsa.time_variation import Series, TimestampSnapshots

# %% tags=["remove_output"]
pypsa_network = pypsa.examples.scigrid_de()

contingency_factor = 0.7
pypsa_network.lines.s_max_pu = contingency_factor
pypsa_network.lines.loc[["316", "527", "602"], "s_nom"] = 1715

pypsa_network.generators["control"] = "PV"
pypsa_network.generators.loc[pypsa_network.generators["bus"] == "492", "control"] = "PQ"

network = typsa.Network.from_pypsa_network(pypsa_network, TimestampSnapshots)

# %%
generation_capacity_by_carrier: dict[str | None, float] = {}
for g in network.generators.all.values():
    if isinstance(g, SimpleGenerator):
        generation_capacity_by_carrier[g.carrier] = (
            generation_capacity_by_carrier.get(g.carrier, 0) + g.p_nom
        )
print(pd.Series(generation_capacity_by_carrier).round(1).to_frame("p_nom"))

# %%
storage_capacity_by_carrier: dict[str | None, float] = {}
for su in network.storage_units.all.values():
    if isinstance(su, SimpleStorageUnit):
        storage_capacity_by_carrier[su.carrier] = (
            storage_capacity_by_carrier.get(su.carrier, 0) + su.p_nom
        )
print(pd.Series(storage_capacity_by_carrier).round(1).to_frame("p_nom"))

# %% tags=["remove_output"]
optimized_network = network.optimize_with_rolling_horizon(horizon=4, overlap=0)

# %%
print(
    optimized_network.dynamic_results.of_all_generators.p.all.T.groupby(
        {g.name: g.carrier for g in optimized_network.generators.all.values()}
    )
    .sum()
    .T
)

# %%
optimized_network.dynamic_results.of_all_storage_units.p.all.sum(axis="columns")

# %%
optimized_network.dynamic_results.of_all_storage_units.state_of_charge.all.sum(
    axis="columns"
)

# %%
now = dt.datetime.fromisoformat("2011-01-01 04:00:00")
loading = optimized_network.dynamic_results.of_all_lines.p0.all.loc[now] / pd.Series(
    optimized_network.all_capacities.lines.all
)
print(loading.describe())

# %%
print(
    optimized_network.dynamic_results.of_all_buses.marginal_price.all.loc[
        now
    ].describe()
)

# %%
carrier = "Wind Onshore"
capacity = generation_capacity_by_carrier[carrier]
p_available = {
    g.name: g.p_max_pu.to_pandas() * g.p_nom
    for g in network.generators.all.values()
    if isinstance(g, SimpleGenerator) and isinstance(g.p_max_pu, Series)
}
generators = network.generators.all
p_available_by_carrier = {
    c: sum(p_available.get(g.name, 0) for g in generators.values() if g.carrier == c)
    for c in network.carriers.all.keys()
}
p_by_carrier = (
    optimized_network.dynamic_results.of_all_generators.p.all.T.groupby(
        {g.name: g.carrier for g in network.generators.all.values()}
    )
    .sum()
    .T
)
p_curtailed_by_carrier = pd.DataFrame(p_available_by_carrier) - p_by_carrier
p_df = pd.DataFrame(
    {
        f"{carrier} capacity": capacity,
        f"{carrier} available": p_available_by_carrier[carrier],
        f"{carrier} dispatched": p_by_carrier[carrier],
        f"{carrier} curtailed": p_curtailed_by_carrier[carrier],
    }
)

# %% tags=["remove_output"]
pf_results, pf_info = optimized_network.pf()

# %%
print((~pf_info.converged).any().any())

# %%
print(
    (
        pf_results.of_all_lines.p0.all.loc[now]
        / pd.Series(optimized_network.all_capacities.lines.all)
    ).describe()
)

# %%
pd.Series(
    {
        line.name: np.rad2deg(
            cast(float, pf_results.of_all_buses.v_ang.all.at[now, line.bus0])
            - cast(float, pf_results.of_all_buses.v_ang.all.at[now, line.bus1])
        )
        for line in network.lines.all.values()
    }
).describe()

# %%
print(cast(pd.Series, pf_results.of_all_buses.q.all.loc[now]).to_frame())
