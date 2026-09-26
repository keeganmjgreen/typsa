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
# # 1-Node Capacity Expansion
#
# *Adapted from: [PyPSA Examples &ndash; 1-Node Capacity Expansion](https://docs.pypsa.org/latest/examples/capacity-expansion-planning-single-node/)*

# %%
from typing import cast

import pandas as pd

import typsa
from typsa.components import (
    Bus,
    Carrier,
    ExtendableGenerator,
    ExtendableLink,
    ExtendableStorageUnit,
    ExtendableStore,
    Load,
    SimpleGenerator,
)
from typsa.costs import annuity
from typsa.time_variation import TimestampedSeries, TimestampSnapshots

# %% [markdown]
# ## Techno-economic assumptions

# %%
YEAR = 2030
url = f"https://raw.githubusercontent.com/PyPSA/technology-data/master/outputs/costs_{YEAR}.csv"
costs = pd.read_csv(url, index_col=["technology", "parameter"])

costs.loc[costs["unit"].str.contains("/kW"), "value"] *= 1e3
costs["unit"].str.replace("/kW", "/MW")

costs = costs["value"].unstack()
costs = costs.fillna({"discount rate": 0.07, "lifetime": 20.0, "FOM": 0.0})

# %%
costs["marginal_cost"] = costs["VOM"] + costs["fuel"] / costs["efficiency"]
# VOM = variable operation and maintenance costs
# The `fuel` cost is in units of EUR/MWh_th (per thermal MWh), which is the cost of
# conversion directly to thermal energy, which is 100% efficient. This needs to be
# divided by the efficiency (MWh_el/MWh_th) of converting to electricity.

# %%
a = costs.apply(lambda x: annuity(x["discount rate"], x["lifetime"]), axis=1)

# %%
costs["capital_cost"] = (a + costs["FOM"] / 100) * costs["investment"]

# %% [markdown]
# ## Wind, solar and load time series

# %%
RESOLUTION = 3  # hours
url = "https://tubcloud.tu-berlin.de/s/9toBssWEdaLgHzq/download/time-series.csv"
ts = pd.read_csv(url, index_col="timestamp", parse_dates=["timestamp"])
ts = cast(pd.DataFrame, ts.loc[::RESOLUTION])

# %%
ts.head(3)

# %% [markdown]
# ## Model initialisation

# %%
network = typsa.Network(TimestampSnapshots(pd.DatetimeIndex(ts.index)))
network.add_components(Bus(name="electricity", carrier="electricity"))

# %% [markdown]
# Adding carriers (this is only necessary for convenience in plotting later):

# %%
COLOR_BY_CARRIER = {
    "wind": "dodgerblue",
    "solar": "gold",
    "hydrogen storage": "black",
    "battery storage": "yellowgreen",
    "load shedding": "darkorange",
    "electrolysis": "magenta",
    "turbine": "red",
    "electricity": "grey",
    "hydrogen": "grey",
}
for carrier_name, color in COLOR_BY_CARRIER.items():
    network.add_components(Carrier(name=carrier_name, color=color))

# %% [markdown]
# Adding load:

# %%
network.add_components(
    Load(name="demand", bus="electricity", p_set=TimestampedSeries(ts["load_mw"]))
)

# %% [markdown]
# Add a load shedding generator with high marginal cost of 2000 €/MWh:

# %%
network.add_components(
    SimpleGenerator(
        name="load shedding",
        bus="electricity",
        carrier="load shedding",
        marginal_cost=2000,
        p_nom=max(ts["load_mw"]),
    )
)

# %% [markdown]
# Adding the variable renewable generators works almost identically, but we also need to supply the capacity factors to the model via the attribute `p_max_pu`.

# %%
network.add_components(
    ExtendableGenerator(
        name="wind",
        bus="electricity",
        carrier="wind",
        p_max_pu=TimestampedSeries(ts["wind_pu"]),
        capital_cost=costs.at["onwind", "capital_cost"],
        marginal_cost=costs.at["onwind", "marginal_cost"],
    )
)

# %%
network.add_components(
    ExtendableGenerator(
        name="solar",
        bus="electricity",
        carrier="solar",
        p_max_pu=TimestampedSeries(ts["pv_pu"]),
        capital_cost=costs.at["solar", "capital_cost"],
        marginal_cost=costs.at["solar", "marginal_cost"],
    )
)

# %% [markdown]
# Adding a 3-hour battery:

# %%
max_hours = 3
network.add_components(
    ExtendableStorageUnit(
        name="battery storage",
        bus="electricity",
        carrier="battery storage",
        max_hours=max_hours,
        capital_cost=(
            costs.at["battery inverter", "capital_cost"]
            + max_hours * costs.at["battery storage", "capital_cost"]
        ),
        efficiency_store=costs.at["battery inverter", "efficiency"],
        efficiency_dispatch=costs.at["battery inverter", "efficiency"],
        cyclic_state_of_charge=True,
    )
)

# %% [markdown]
# Adding a hydrogen storage system consisting of electrolyser, hydrogen turbine and underground storage, which can all be flexibly optimised:

# %%
network.add_components(Bus(name="hydrogen", carrier="hydrogen"))

# %%
network.add_components(
    ExtendableLink(
        name="electrolysis",
        bus0="electricity",
        bus1="hydrogen",
        carrier="electrolysis",
        efficiency=costs.at["electrolysis", "efficiency"],
        capital_cost=costs.at["electrolysis", "capital_cost"],
    )
)

# %%
network.add_components(
    ExtendableLink(
        name="turbine",
        bus0="hydrogen",
        bus1="electricity",
        carrier="turbine",
        efficiency=costs.at["OCGT", "efficiency"],
        capital_cost=(
            costs.at["OCGT", "capital_cost"] / costs.at["OCGT", "efficiency"]
        ),
    )
)

# %%
network.add_components(
    ExtendableStore(
        name="hydrogen storage",
        bus="hydrogen",
        carrier="hydrogen storage",
        capital_cost=costs.at["hydrogen storage underground", "capital_cost"],
        e_cyclic=True,
    )
)

# %% [markdown]
# ### Model run

# %%
optimized_network, _ = network.optimize()

# %% [markdown]
# ### Model evaluation

# %% [markdown]
# Total system cost by technology:

# %%
tsc = (
    pd.concat(
        [optimized_network.statistics.capex(), optimized_network.statistics.opex()],
        axis="columns",
    )
    .sum(axis="columns")
    .div(1e9)
)
tsc

# %%
tsc.sum()

# %% [markdown]
# The optimised capacities in GW (GWh for `Store` component):

# %%
optimized_network.statistics.optimal_capacity().div(1e3)

# %% [markdown]
# Energy balances on electricity side (in TWh):

# %%
optimized_network.statistics.energy_balance(
    bus_carrier="electricity"
).sort_values().div(1e6)

# %% [markdown]
# Energy balances plot as time series (in MW):

# %%
optimized_network.statistics.energy_balance.plot.area(
    linewidth=0, bus_carrier="electricity"
)

# %% [markdown]
# Price time series for electricity and hydrogen:

# %%
optimized_network.dynamic_results.of_all_buses.marginal_price.all.plot(figsize=(7, 2))
