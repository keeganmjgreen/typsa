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
# # Quickstart 1 &ndash; Markets
#
# *Adapted from: [PyPSA Quickstart 1 &ndash; Markets](https://docs.pypsa.org/latest/examples/example-1/)*

# %%
import typsa
from typsa.components import (
    Bus,
    Carrier,
    CustomLineParameters,
    Load,
    SimpleGenerator,
    SimpleLine,
)

# %% [markdown]
# ## Defining the Network

# %%
network = typsa.Network()

network.add_components(Carrier(name="AC"))
network.add_components(
    zone_1 := Bus(name="zone_1"),
    zone_2 := Bus(name="zone_2"),
)
network.add_components(
    Load(
        name="load_1",
        bus=zone_1.name,
        p_set=500,
    ),
    Load(
        name="load_2",
        bus=zone_2.name,
        p_set=1500,
    ),
)
network.add_components(
    SimpleGenerator(
        name="gen_1",
        bus=zone_1.name,
        p_nom=2000,
        marginal_cost=10,
        marginal_cost_quadratic=0.005,
    ),
    SimpleGenerator(
        name="gen_2",
        bus=zone_2.name,
        p_nom=2000,
        marginal_cost=13,
        marginal_cost_quadratic=0.01,
    ),
)
network.add_components(
    SimpleLine(
        name="line_1",
        bus0="zone_1",
        bus1="zone_2",
        parameters=CustomLineParameters(x=0.01),
        s_nom=400,
        carrier="AC",
    ),
)

# %% [markdown]
# ## Optimizing the Network

# %% tags=["remove_output"]
optimized_network, _ = network.optimize()

# %%
print(optimized_network.dynamic_results.of_all_generators.p)

# %%
print(optimized_network.dynamic_results.of_all_buses.marginal_price)

# %%
print(optimized_network.dynamic_results.of_all_lines.p1)
