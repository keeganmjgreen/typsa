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
# # Demand and Supply Bids in Electricity Markets
#
# *Adapted from: [PyPSA Examples &ndash; Demand and Supply Bids in Electricity Markets](https://docs.pypsa.org/latest/examples/demand-supply-bids/)*

# %%
from dataclasses import dataclass

import typsa
from typsa.components import Bus, SimpleGenerator, SimpleLine


# %%
@dataclass
class Bid:
    price: float
    quantity: float
    zone: str


supply_bids = [
    Bid(0, 120, "north"),
    Bid(15, 100, "south"),
    Bid(20, 50, "north"),
    Bid(36, 60, "north"),
    Bid(60, 70, "south"),
    Bid(150, 60, "north"),
    Bid(200, 50, "south"),
]
demand_bids = [
    Bid(200, 250, "south"),
    Bid(90, 80, "north"),
    Bid(75, 20, "north"),
    Bid(65, 40, "south"),
    Bid(24, 60, "south"),
]


# %%
def build_network(multi_zone: bool) -> typsa.Network:
    network = typsa.Network()
    single_zone_name = "single-zone"
    bus_names = ["north", "south"] if multi_zone else [single_zone_name]
    network.add_components(*(Bus(name=n) for n in bus_names))
    for i, bid in enumerate(supply_bids):
        network.add_components(
            SimpleGenerator(
                name=f"supply_{i}",
                bus=(bid.zone if multi_zone else single_zone_name),
                p_nom=bid.quantity,
                marginal_cost=bid.price,
            )
        )
    for i, bid in enumerate(demand_bids):
        network.add_components(
            SimpleGenerator(
                name=f"demand_{i}",
                bus=(bid.zone if multi_zone else single_zone_name),
                p_nom=bid.quantity,
                sign=-1,
                marginal_cost=(-1 * bid.price),
            )
        )
    return network


# %% [markdown]
# ## Single Market Zone

# %%
network_1z = build_network(multi_zone=False)

# %%
optimized_network_1z, optimization_info_1z = network_1z.optimize()

# %%
print(optimized_network_1z.model.objective)

# %%
print(optimized_network_1z.model.constraints["Bus-nodal_balance"])

# %%
print(optimized_network_1z.model.constraints["Generator-fix-p-upper"])
print(optimized_network_1z.model.constraints["Generator-fix-p-lower"])

# %%
print(optimized_network_1z.dynamic_results.of_all_buses.marginal_price.all)

# %%
print(optimized_network_1z.dynamic_results.of_all_generators.p.all)

# %% [markdown]
# ## Two-Zone Market without Interconnection

# %%
network_2z = build_network(multi_zone=True)

# %%
optimized_network_2z, optimization_info_2z = network_2z.optimize()

# %%
print(optimized_network_2z.dynamic_results.of_all_buses.marginal_price.all)

# %%
print(optimization_info_1z.total_system_cost)
print(optimization_info_2z.total_system_cost)

# %% [markdown]
# ## Two-Zone Market with Interconnection Line

# %%
network_2z.add_components(
    SimpleLine(name="line", bus0="north", bus1="south", s_nom=100)
)
optimized_network_2zl, optimization_info_2zl = network_2z.optimize()

# %%
print(optimization_info_2zl.total_system_cost)
print(optimized_network_2zl.dynamic_results.of_all_buses.marginal_price.all)
