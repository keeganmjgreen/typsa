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
# # Negative LMPs from Line Congestion
#
# *Adapted from: [PyPSA Examples &ndash; Negative LMPs from Line Congestion](https://docs.pypsa.org/latest/examples/negative-prices-kvl-baker/)*

# %%
import pandas as pd

import typsa
from typsa.components import (
    Bus,
    Coordinates,
    CustomLineParameters,
    Load,
    SimpleGenerator,
    SimpleLine,
)

# %%
network = typsa.Network()

# %%
network.add_components(
    bus1 := Bus(name="Bus1", coordinates=Coordinates(x=0, y=2)),
    bus2 := Bus(name="Bus2", coordinates=Coordinates(x=2, y=2)),
    bus3 := Bus(name="Bus3", coordinates=Coordinates(x=1, y=0)),
)

# %%
network.add_components(
    SimpleGenerator(name="Gen1", bus=bus1.name, p_nom=100, marginal_cost=10),
    SimpleGenerator(name="Gen2", bus=bus2.name, p_nom=100, marginal_cost=20),
    SimpleGenerator(name="Gen3", bus=bus3.name, p_nom=100, marginal_cost=100),
)

# %%
# Add a load of 100 MW at Bus2
network.add_components(Load(name="Load3", bus=bus3.name, p_set=100))

# %%
params = CustomLineParameters(x=1)
network.add_components(
    SimpleLine(
        name="Line12", bus0=bus1.name, bus1=bus2.name, parameters=params, s_nom=100
    ),
    SimpleLine(
        name="Line23", bus0=bus2.name, bus1=bus3.name, parameters=params, s_nom=100
    ),
    SimpleLine(
        name="Line13", bus0=bus1.name, bus1=bus3.name, parameters=params, s_nom=10
    ),
)

# %%
optimized_network, optimization_info = network.optimize()

# %%
print(f"Objective value: {optimization_info.objective_value} €")

# %%
optimized_network.dynamic_results.of_all_generators.p.all

# %%
optimized_network.dynamic_results.of_all_lines.p0.all

# %%
optimized_network.dynamic_results.of_all_buses.marginal_price.all

# %% [markdown]
# ## Part 2: Relieving line congestion

# %% [markdown]
# To see what happens when we relieve the nodal balance at Bus1, we attach a load of 1 MW.

# %%
network.add_components(Load(name="Load1", bus=bus1.name, p_set=1))

# %%
optimized_network, optimization_info = network.optimize()

# %%
print(f"Objective value: {optimization_info.objective_value} €")

# %%
optimized_network.dynamic_results.of_all_generators.p.all

# %%
optimized_network.dynamic_results.of_all_lines.p0.all

# %% [markdown]
# ## Part 3: Plotting the regional dispatch and flows

# %%
bus_size = {
    k: v.loc["now"].sum()
    for k, v in optimized_network.dynamic_results.of_all_generators.p.grouped_by_bus.items()
}

line_flows = optimized_network.dynamic_results.of_all_lines.p0.all.loc["now"]
bus_color = optimized_network.dynamic_results.of_all_buses.marginal_price.all.loc["now"]
line_loading = line_flows / pd.Series(optimized_network.all_capacities.lines.all)

# %%
network.plot.map(  # type: ignore
    bus_size=(pd.Series(bus_size) / 8000),
    line_width=(line_flows / 5),
    line_flow=(line_flows / 30),
    bus_color=bus_color,
    line_color=line_loading,
)
