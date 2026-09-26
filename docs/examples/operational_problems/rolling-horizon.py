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
# # Rolling-Horizon Optimization
#
# *Adapted from: [PyPSA Examples &ndash; Rolling-Horizon Optimization](https://docs.pypsa.org/latest/examples/rolling-horizon/)*

# %%
import matplotlib.pyplot as plt
import pandas as pd

import typsa
from typsa.components import Bus, Load, SimpleGenerator, SimpleStorageUnit
from typsa.network import OptimizedNetwork
from typsa.time_variation import TimestampedSeries, TimestampSnapshots

# %%
p_max_pu = pd.read_csv(
    "https://model.energy/data/time-series-f17c3736a2719ce7da58484180d89e2d.csv",
    index_col=0,
    parse_dates=True,
)["onwind"]

start_date = "2011-03-01 00:00:00"
end_date = "2011-03-03 23:00:00"

p_max_pu_select = p_max_pu[start_date:end_date]
p_max_pu_select.plot(ylabel="Capacity Factor")

# %%
network = typsa.Network(
    snapshots=TimestampSnapshots(timestamps=pd.DatetimeIndex(p_max_pu_select.index))
)
network.add_components(
    company := Bus(name="company"),
    Load(name="demand", bus=company.name, p_set=25, carrier="load"),
    SimpleGenerator(
        name="grid", bus=company.name, p_nom=30, marginal_cost=150, carrier="grid"
    ),
    SimpleGenerator(
        name="onwind",
        bus=company.name,
        p_max_pu=TimestampedSeries(p_max_pu_select),
        p_nom=200,
        carrier="onwind",
    ),
    SimpleStorageUnit(
        name="battery",
        bus=company.name,
        p_nom=20,
        carrier="battery",
        efficiency_store=0.95,
        efficiency_dispatch=0.95,
        max_hours=8,
    ),
)

# %%
optimized_network, _ = network.optimize()

# %%
optimized_network_24h_horizon = network.optimize_with_rolling_horizon(
    horizon=24, overlap=0, log_to_console=False
)

# %%
supply_comparison = pd.concat(
    {
        "Perfect Foresight": optimized_network.statistics.supply(),  # type: ignore
        "Rolling Horizon": optimized_network_24h_horizon.statistics.supply(),
    },
    axis="columns",
).round(2)
print(supply_comparison)

# %%
fig, (ax1, ax2) = plt.subplots(2, 1, sharex=True)

ax1.plot(
    optimized_network.snapshots.timestamps,
    optimized_network.dynamic_results.of_all_storage_units.state_of_charge.all,
    label="Perfect Foresight",
)
ax1.plot(
    optimized_network_24h_horizon.snapshots.timestamps,
    optimized_network_24h_horizon.dynamic_results.of_all_storage_units.state_of_charge.all,
    label="Rolling Horizon (24, 0)",
)
ax1.set_ylabel("State of Charge (MWh)")
ax1.set_title("Battery State of Charge")
ax1.legend(loc="upper left")

ax2.plot(p_max_pu_select.index, p_max_pu_select.values)
ax2.set_ylabel("Capacity Factor")
ax2.set_title("Onshore Wind Capacity Factor")

# %%
fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 7))

# Top subplot - Perfect Foresight Network
optimized_network.statistics.energy_balance(groupby_time=False).droplevel(0).groupby(
    "carrier"
).sum().drop("load").T.plot(
    ax=ax1,
    title="Dispatch - Perfect Foresight",
)
ax1.axhline(y=25, color="k", linestyle="--", label="Load")
ax1.axhline(y=0, color="k", linestyle=":")
ax1.set_ylabel("MW")
ax1.legend(ncol=4)

# Bottom subplot - Rolling Horizon Network
optimized_network_24h_horizon.statistics.energy_balance(groupby_time=False).droplevel(
    0
).groupby("carrier").sum().drop("load").T.plot(
    ax=ax2,
    title="Dispatch - Rolling Horizon",
)
ax2.axhline(y=25, color="k", linestyle="--", label="Load")
ax2.axhline(y=0, color="k", linestyle=":")
ax2.set_ylabel("MW")
ax2.legend(ncol=4)

# %%
configs = [(12, 0), (24, 2), (28, 4), (36, 12), (48, 24)]
scenario_names = (
    ["Perfect Foresight"] + ["RH (24,0)"] + [f"RH ({h},{o})" for h, o in configs]
)

results: dict[str, OptimizedNetwork[TimestampSnapshots]] = {}
results["Perfect Foresight"] = optimized_network
results["RH (24,0)"] = optimized_network_24h_horizon

for h, o in configs:
    name = f"RH ({h},{o})"
    results[name] = network.optimize_with_rolling_horizon(
        horizon=h, overlap=o, log_to_console=False
    )

# %%
supply_comparison = pd.concat(
    [results[s].statistics.supply() for s in scenario_names], axis="columns"
)
supply_comparison.columns = scenario_names
print(supply_comparison)

# %%
fig, ax = plt.subplots(figsize=(10, 6))

for i, s in enumerate(scenario_names):
    ax.plot(  # type: ignore
        results[s].snapshots.timestamps,
        results[s].dynamic_results.of_all_storage_units.state_of_charge.all,
        label=s,
        ls="-" if i == 0 else "--",
    )

ax.legend()
ax.set_ylabel("State of Charge (MWh)")

# %%
opex_comparison = pd.concat(
    [results[s].statistics.opex() for s in scenario_names], axis="columns"
)
opex_comparison.columns = scenario_names
opex_comparison_diff = round(
    (opex_comparison - results["Perfect Foresight"].statistics.opex().iloc[0]) / 1e3, 2
)
print(opex_comparison_diff)
