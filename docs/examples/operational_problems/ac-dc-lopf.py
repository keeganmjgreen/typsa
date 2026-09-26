# ---
# jupyter:
#   jupytext:
#     text_representation:
#       extension: .py
#       format_name: percent
#       format_version: '1.3'
#       jupytext_version: 1.19.1
#   kernelspec:
#     display_name: .venv
#     language: python
#     name: python3
# ---

# %% [markdown]
# # Meshed AC-DC Networks
#
# *Adapted from: [PyPSA Examples &ndash; ac-dc-lopf](https://docs.pypsa.org/latest/examples/ac-dc-lopf/)*

# %%
import pandas as pd
import pypsa

import typsa
from typsa.time_variation import TimestampSnapshots

# %% tags=["remove_output"]
pypsa_network = pypsa.examples.ac_dc_meshed()
pypsa_network.links.at["Norwich Converter", "p_nom_extendable"] = False
network = typsa.Network.from_pypsa_network(pypsa_network, TimestampSnapshots)

# %%
topology_determined_network = network.determine_network_topology()
sub_networks_df = pd.DataFrame(
    map(dict, topology_determined_network.sub_networks)
).set_index("name", drop=False)
sub_networks_df["n_branches"] = sub_networks_df.index.map(
    {k: len(v) for k, v in topology_determined_network.branches_by_sub_network.items()}
)
sub_networks_df["n_buses"] = sub_networks_df.index.map(
    {k: len(v) for k, v in topology_determined_network.buses_by_sub_network.items()}
)
print(sub_networks_df)

# %% tags=["remove_output"]
optimized_network, optimization_info = network.optimize()

# %%
print(f"{optimization_info.objective_value = }")

# %%
print(f"{optimization_info.total_system_cost = }")

# %%
optimized_network.static_results.capacities.generators

# %%
print(optimized_network.dynamic_results.of_all_generators.p)

# %%
optimized_network.dynamic_results.of_all_buses.marginal_price.all.mean(axis="columns")

# %%
print(optimized_network.dynamic_results.of_all_links.p0.all.round(2))

# %%
print(optimized_network.dynamic_results.of_all_lines.p0.all.round(2))

# %%
print(optimized_network.dynamic_results.of_all_buses.p.all.round(2))
