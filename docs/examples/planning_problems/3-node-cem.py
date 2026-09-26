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
# # 3-Node Capacity Expansion
#
# *Adapted from: [PyPSA Examples &ndash; 3-Node Capacity Expansion](https://docs.pypsa.org/latest/examples/3-node-cem/)*

# %%
# import cartopy.crs as ccrs

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pypsa

import typsa
from typsa.components import (
    Bus,
    Carrier,
    Coordinates,
    ExtendableGenerator,
    Load,
    SimpleGenerator,
)
from typsa.components.link import ExtendableLink
from typsa.components.store import ExtendableStore
from typsa.costs import annuity
from typsa.time_variation import TimestampedSeries, TimestampSnapshots

RESOLUTION = 3  # 3-hourly

# %%
REGIONS = {
    "VIC": Coordinates(x=145.01, y=-37.81),
    "SA": Coordinates(x=138.63, y=-34.93),
    "NSW": Coordinates(x=151.20, y=-33.87),
}

# %%
CAPACITY_FACTOR_CSV_URL_BY_REGION = {
    "VIC": "https://model.energy/data/time-series-c3ec7795e4d52617defed46495899b50.csv",
    "SA": "https://model.energy/data/time-series-efcb605660bd6f9db75fc7c5b3fd5379.csv",
    "NSW": "https://model.energy/data/time-series-ef16f3da1c24442d7efac9d7c4a0ce05.csv",
}

p_max_pu = pd.concat(
    {
        region_name: pd.read_csv(url, index_col=0, parse_dates=[0])
        for region_name, url in CAPACITY_FACTOR_CSV_URL_BY_REGION.items()
    },
    axis=1,
)

# %%
REGION_SHAPES_URL = "https://media.githubusercontent.com/media/wmgeolab/geoBoundaries/bdfb316b1fdcac1473051979152cac0943c549fa/releaseData/gbOpen/AUS/ADM1/geoBoundaries-AUS-ADM1-all.zip"

gdf = gpd.read_file(REGION_SHAPES_URL, layer="geoBoundaries-AUS-ADM1_simplified")  # type: ignore
gdf.index = gdf["shapeISO"].str.split("-").str[1]
gdf = gdf.loc[list(REGIONS.keys())]

# %%
P_MAX_PU_URL = "https://tubcloud.tu-berlin.de/s/oPQbAebrciFBZP2/download/australia-example-p_max_pu.csv"
p_max_pu = pd.read_csv(P_MAX_PU_URL, index_col=0, parse_dates=[0], header=[0, 1])
print(p_max_pu.head(3))

P_SET_URL = "https://tubcloud.tu-berlin.de/s/8C6d7z3HxE7yZi9/download/australia-example-p_set.csv"
p_set = pd.read_csv(P_SET_URL, index_col=0, parse_dates=[0])
print(p_set.head(3))

# %%
network = typsa.Network(
    snapshots=TimestampSnapshots(pd.DatetimeIndex(p_max_pu.index[::RESOLUTION]))
)

for region_name, coordinates in REGIONS.items():
    network.add_components(Bus(name=region_name, coordinates=coordinates))

# %%
COLOR_BY_CARRIER = {
    "solar": "gold",
    "wind": "steelblue",
    "load shedding": "indianred",
    "battery charger": "lightgreen",
    "battery discharger": "lightgreen",
    "battery storage": "grey",
    "battery": "grey",
    "electrolysis": "violet",
    "turbine": "violet",
    "hydrogen storage": "orchid",
    "hydrogen": "orchid",
    "AC": "black",
    "HVDC": "lightseagreen",
    "load": "slategrey",
}
for carrier_name, color in COLOR_BY_CARRIER.items():
    network.add_components(Carrier(name=carrier_name, color=color))

# %%
for region_name in REGIONS:
    network.add_components(
        Load(
            name=f"{region_name} load",
            bus=region_name,
            p_set=TimestampedSeries(p_set[region_name]),
            carrier="load",
        )
    )

# %%
for region_name in REGIONS:
    network.add_components(
        ExtendableGenerator(
            name=f"{region_name} wind",
            bus=region_name,
            p_max_pu=TimestampedSeries(p_max_pu[region_name, "onwind"]),
            capital_cost=(annuity(0.05, 30) * 2_000_000),
            marginal_cost=0.5,
            carrier="wind",
        )
    )
    network.add_components(
        ExtendableGenerator(
            name=f"{region_name} solar",
            bus=region_name,
            p_max_pu=TimestampedSeries(p_max_pu[region_name, "solar"]),
            capital_cost=(annuity(0.05, 30) * 700_000),
            carrier="solar",
        )
    )

# %%
for region_name in REGIONS:
    network.add_components(
        SimpleGenerator(
            name=f"{region_name} load shedding",
            bus=region_name,
            p_nom=p_set[region_name].max(),
            marginal_cost=3000,
            carrier="load shedding",
        )
    )

# %%
optimized_network, _ = network.optimize()

# %%
print(optimized_network.statistics.energy_balance().div(1e6).round(2).sort_values())

average_cost = (
    (
        optimized_network.statistics.capex().sum()
        + optimized_network.statistics.opex().sum()
    )
    / p_set.sum().sum()
    / RESOLUTION
)

print(f"Average cost: {average_cost:.2f} AUD/MWh")

# %%
# Create an empty figure with a Cartopy projection
crs = ccrs.PlateCarree()
fig, ax = plt.subplots(figsize=(10, 6), subplot_kw={"projection": crs})

# Use the energy balance statistics to prepare the bus sizes and plot the network
bus_size = network.statistics.energy_balance(groupby=["bus", "carrier"]).droplevel(
    "component"
)
network.plot(ax=ax, bus_size=bus_size / 4e7, margin=0.75, bus_split_circle=True)

# Load the shapefiles and add them to the plot colored by average LMP
prices = network.buses_t.marginal_price.mean()
gdf = gpd.read_file(
    "https://tubcloud.tu-berlin.de/s/4n9PegitETESBGR/download/australia-example-shapes.geojson"
).set_index("index")
gdf.to_crs(crs).plot(ax=ax, column=prices, cmap="RdYlGn_r", vmin=90, vmax=240)

# Add a legend for the LMP color scale
norm = plt.Normalize(vmin=90, vmax=240)
sm = plt.cm.ScalarMappable(cmap="RdYlGn_r", norm=norm)
fig.colorbar(sm, ax=ax, label="LMP [AUD/MWh]", shrink=0.4)

# %%
for region_name, center in REGIONS.items():
    network.add_components(
        Bus(name=f"{region_name} hydrogen", carrier="hydrogen", coordinates=center)
    )
    network.add_components(
        ExtendableLink(
            name=f"{region_name} electrolysis",
            bus0=region_name,
            bus1=f"{region_name} hydrogen",
            carrier="electrolysis",
            efficiency=0.7,
            capital_cost=(annuity(0.05, 25) * 2_500_000),
        )
    )
    network.add_components(
        ExtendableLink(
            name=f"{region_name} turbine",
            bus0=f"{region_name} hydrogen",
            bus1=region_name,
            carrier="turbine",
            efficiency=0.4,
            capital_cost=(annuity(0.05, 25) * 2_000_000),
        )
    )
    network.add_components(
        ExtendableStore(
            name=f"{region_name} hydrogen storage",
            bus=f"{region_name} hydrogen",
            carrier="hydrogen storage",
            capital_cost=(annuity(0.05, 30) * 80),
            e_cyclic=True,
        )
    )
    network.add_components(
        Bus(name=f"{region_name} battery", carrier="battery", coordinates=center)
    )
    network.add_components(
        ExtendableLink(
            name=f"{region_name} battery charger",
            bus0=region_name,
            bus1=f"{region_name} battery",
            carrier="battery charger",
            efficiency=0.95,
            capital_cost=(annuity(0.05, 10) * 300_000),
        )
    )
    network.add_components(
        ExtendableLink(
            name=f"{region_name} battery discharger",
            bus0=f"{region_name} battery",
            bus1=region_name,
            carrier="battery discharger",
            efficiency=0.95,
        )
    )
    network.add_components(
        ExtendableStore(
            name=f"{region_name} battery storage",
            bus=f"{region_name} battery",
            carrier="battery storage",
            capital_cost=(annuity(0.05, 25) * 250_000),
            e_cyclic=True,
        )
    )


# %%
def battery_constraint(n: pypsa.Network, sns: pd.Index) -> None:
    """Constraint to ensure that the nominal capacity of battery chargers and dischargers are in a fixed ratio."""
    dischargers_i = n.links[n.links.index.str.contains(" discharger")].index
    chargers_i = n.links[n.links.index.str.contains(" charger")].index

    eff = n.links.efficiency[dischargers_i].values
    lhs = n.model["Link-p_nom"].loc[chargers_i]
    rhs = n.model["Link-p_nom"].loc[dischargers_i] * eff

    n.model.add_constraints(lhs == rhs, name="Link-charger_ratio")


network.optimize(extra_functionality=battery_constraint, solver_name="gurobi")

# %% [markdown]
# A look at the new energy balance shows use of both battery and hydrogen storage, as well as a shift from wind to solar generation compared to the previous run.
# In fact, overall, we see more generation from wind and solar than the load, in order to compansate for the losses in the storage systems.
# There is a difference of around 5 TWh between power consumption and injection of the battery and a 15 TWh difference between electrolyser electricity consumption and turbine electricity production. Yet, overall, average costs are reduced drastically to 100.51 AUD/MWh.

# %%
display(
    network.statistics.energy_balance(bus_carrier="AC").div(1e6).round(2).sort_values()
)  # TWh

average_cost = (
    (network.statistics.capex().sum() + network.statistics.opex().sum())
    / network.loads_t.p_set.sum().sum()
    / RESOLUTION
)

print(f"Average cost: {average_cost:.2f} AUD/MWh")

# %% [markdown]
# Again, we can show these results spatially disagreggated on a map. The upper and lower half circles are still equal because no imbalances are possible due to the lack of transmission links. However, we can now see green elements for battery and purple elements for hydrogen storage, in addition to wind and solar generation.

# %%
bus_size = (
    network.statistics.energy_balance(groupby=["bus", "carrier"])
    .droplevel("component")
    .loc[REGIONS]
)

network.plot(bus_size=bus_size / 4e7, margin=0.75, bus_split_circle=True)
# %% [markdown]
# Of course, there are other plots we can create from the optimised model, for instance, a price duration curve for Victoria.
# For this we sort the time series of bus marginal prices in descending order and reindex to a relative axis from 0% to 100%:

# %%
pdc = (
    network.buses_t.marginal_price["VIC"]
    .sort_values(ascending=False)
    .reset_index(drop=True)
)
pdc.index = np.arange(0, 100, 100 / len(pdc.index))
pdc.plot(
    ylim=[0, 1000], xlim=[0, 100], xlabel="Share of time [%]", ylabel="Price [AUD/MWh]"
)

# %% [markdown]
# As a final modelling step, we will now add transmission links between the regions. By modelling the interconnectors as bidirectional links, we will assume that they are controllable point-to-point HVDC connections (rather than lines subject to Kirchhoff's Voltage Law). They are also assumed to be lossless, otherwise a similar workaround with two unidirectional links as for battery inverters has to be implemented. The cost of the transmission links is length-dependent and set to 1000 AUD/MW/km.

# %%
connections = [
    ("VIC", "NSW", 700),  # km
    ("VIC", "SA", 650),  # km
    ("NSW", "SA", 1150),  # km
]

for bus0, bus1, length in connections:
    network.add(
        "Link",
        f"{bus0}-{bus1}",
        bus0=bus0,
        bus1=bus1,
        carrier="HVDC",
        p_nom_extendable=True,
        capital_cost=(annuity(0.05, 40) * 1_000 * length),
        p_min_pu=-1,  # bidirectional
    )

# %%
network.optimize(extra_functionality=battery_constraint, solver_name="gurobi")

# %% [markdown]
# With transmission enabled, we can see that the average costs are reduced further to 93.00 AUD/MWh.
# This is achieved as the interconnection facilitates the integration of wind variability across regions,
# reducing curtailment and the some need for hydrogen storage. The energy mix also shifts slightly from solar towards wind.

# %%
display(
    network.statistics.energy_balance(bus_carrier="AC").div(1e6).round(2).sort_values()
)  # TWh

average_cost = (
    (network.statistics.capex().sum() + network.statistics.opex().sum())
    / network.loads_t.p_set.sum().sum()
    / RESOLUTION
)

display(f"Average cost: {average_cost:.2f} AUD/MWh")

# %% [markdown]
# Now, we can add further elements to the map, such as the interconnector capacities, the net flow direction as well as the average loading of the interconnectors, which show how Victoria becomes a net importer of electricity from New South Wales and South Australia.

# %%
bus_size = (
    network.statistics.energy_balance(bus_carrier="AC", groupby=["bus", "carrier"])
    .droplevel("component")
    .loc[REGIONS]
    .drop("HVDC", level="carrier")
)

link_flow = network.links_t.p0.mean()[network.links.carrier == "HVDC"]

link_width = network.links.p_nom_opt[network.links.carrier == "HVDC"]

link_loading = (
    network.links_t.p0.abs().mean()[network.links.carrier == "HVDC"] / link_width
)

network.plot(
    bus_size=bus_size / 4e7,
    margin=0.75,
    bus_split_circle=True,
    link_flow=link_flow / 50,
    link_width=link_width / 1e3,
    link_color=link_loading,
)

# %% [markdown]
# Of course, we can also just retrieve the optimised interconnector capacities as `pandas.Series`.

# %%
network.links.query("carrier == 'HVDC'").p_nom_opt.round(2)

# %% [markdown]
# A further interesting insight reveals itself when we plto the interconnector flows over the year (here as weekly rolling averages).
# The seasonality of the link between Victoria and New South Wales is striking, with VIC exporting to NSW in winter and importing in summer (Southern Hemisphere!).

# %%
network.links_t.p0.loc[:, network.links.carrier == "HVDC"].rolling("7d").mean().plot(
    ylim=[-2500, 2500], grid=True
)

# %% [markdown]
# Also the state of charge profile of the hydrogen storage shows a clear seasonal pattern, with the storage being full in summer and empty in winter (Southern Hemisphere!).

# %%
network.stores_t.e.filter(like="hydrogen").sum(axis=1).div(1e6).plot(
    ylabel="Hydrogen storage [TWh]", grid=True
)

# %% [markdown]
# Finally, there are some more functions to interactively plot hourly energy balance time series for different carriers, such as electricity:

# %%
network.statistics.energy_balance.iplot.area(bus_carrier="AC")
