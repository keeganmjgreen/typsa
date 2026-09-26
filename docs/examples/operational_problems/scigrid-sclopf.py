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
# # Security-Constrained LOPF
#
# *Adapted from: [PyPSA Examples &ndash; Security-Constrained LOPF](https://docs.pypsa.org/latest/examples/scigrid-sclopf/)*

# %% tags=["remove_output"]
from typing import cast

import pandas as pd
import pypsa

import typsa
from typsa.network import OptimizedNetwork
from typsa.time_variation import TimestampSnapshots

# %% tags=["remove_output"]
pypsa_network = pypsa.examples.scigrid_de()

for line_name in ["316", "527", "602"]:
    pypsa_network.lines.loc[line_name, "s_nom"] = 1200

network = typsa.Network.from_pypsa_network(pypsa_network, TimestampSnapshots)

now = network.snapshots.timestamps[0]

# %% tags=["remove_output"]
network.plot(bus_size=0)  # type: ignore

# %% tags=["remove_output"]
lopf_network, _ = network.optimize(TimestampSnapshots([now]))

# %%
lopf_opex = lopf_network.statistics.opex().sum()
print(f"{lopf_opex = }")

# %% tags=["remove_output"]
line_loadings = cast(
    pd.Series, lopf_network.dynamic_results.of_all_lines.p0.all.loc[now]
) / pd.Series(lopf_network.all_capacities.lines.all)
lines = network.lines.all
branch_outages = [lines[outage] for outage in line_loadings.nlargest(30).index]
sclopf_network, _ = network.optimize_security_constrained(
    TimestampSnapshots([now]),
    branch_outages,
    log_to_console=True,
)

# %%
sclopf_opex = sclopf_network.statistics.opex().sum()
print(f"{sclopf_opex = }")


# %%
def get_bus_size(network: OptimizedNetwork[TimestampSnapshots]) -> pd.Series:
    d = network.dynamic_results
    generators_p = {
        k: v.loc[now].sum() for k, v in d.of_all_generators.p.grouped_by_bus.items()
    }
    storage_units_p = {
        k: v.loc[now].sum() for k, v in d.of_all_storage_units.p.grouped_by_bus.items()
    }
    return pd.Series(generators_p) + pd.Series(storage_units_p)


def plot_network(network: OptimizedNetwork[TimestampSnapshots]) -> None:
    line_flows = network.dynamic_results.of_all_lines.p0.all.loc[now]
    bus_color = network.dynamic_results.of_all_buses.marginal_price.all.loc[now]
    line_loading = network.dynamic_results.of_all_lines.p0.all.abs().loc[
        now
    ] / pd.Series(network.all_capacities.lines.all)
    network.plot(
        bus_size=(get_bus_size(network) / 30_000),
        bus_color=bus_color,
        bus_cmap="Reds",
        line_color=line_loading,
        line_flow=(line_flows / 50),
    )  # type: ignore


# %% tags=["remove_output"]
plot_network(lopf_network)

# %% tags=["remove_output"]
plot_network(sclopf_network)

# %% tags=["remove_output"]
lopf_bus_sizes = get_bus_size(lopf_network)
sclopf_bus_sizes = get_bus_size(sclopf_network)

bus_size = sclopf_bus_sizes - lopf_bus_sizes

sclopf_network.plot(
    bus_size=(bus_size.abs() / 30000),
    bus_color=(bus_size.map(lambda x: "b" if x < 0 else "r")),
)  # type: ignore

# %% tags=["remove_output"]
sclopf_contingency = sclopf_network.lpf_contingency(
    TimestampSnapshots([now]), branch_outages
)

# %%
line_ratings = {
    ("Line", k): v for k, v in sclopf_network.all_capacities.lines.all.items()
}

transformer_ratings = {
    ("Transformer", k): v
    for k, v in sclopf_network.all_capacities.transformers.all.items()
}
branch_ratings = {**line_ratings, **transformer_ratings}

# %%
max_loading = (
    sclopf_contingency.to_df().divide(pd.Series(branch_ratings), axis="index").max()
)
print(max_loading)
