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
# # Electricity Markets
#
# *Adapted from: [PyPSA Examples &ndash; Electricity Markets](https://docs.pypsa.org/latest/examples/simple-electricity-market-examples/)*
#
# PyPSA seeks to minimize the total cost of a network. Because this includes operational costs of electricity market resources such as generators, PyPSA can be used to model electricity markets and clear them. When an electricity market is cleared, it determines which generators to schedule/dispatch as well as the market-clearing price(s).
#
# This example shows how to use TyPSA to model increasingly complex electricity markets.

# %%
import datetime as dt
from typing import Literal

import pandas as pd

import typsa
from typsa.components import (
    Bus,
    Carrier,
    Load,
    SimpleGenerator,
    SimpleLink,
    SimpleStorageUnit,
)
from typsa.time_variation import IntegerSnapshots, RangedSeries, Static

# %%
type Tech = Literal["Wind", "Hydro", "Coal", "Gas", "Oil"]
type Country = Literal["South Africa", "Mozambique", "Eswatini"]

MARGINAL_COST_LOOKUP: dict[Tech, float] = {
    "Wind": 0,
    "Hydro": 0,
    "Coal": 30,
    "Gas": 60,
    "Oil": 80,
}
POWER_PLANT_P_NOM_LOOKUP: dict[Country, dict[Tech, float]] = {
    "South Africa": {"Coal": 35000, "Wind": 3000, "Gas": 8000, "Oil": 2000},
    "Mozambique": {"Hydro": 1200},
    "Eswatini": {"Hydro": 600},
}
TRANSMISSION_LOOKUP: dict[tuple[Country, Country], float] = {
    ("South Africa", "Mozambique"): 500,
    ("South Africa", "Eswatini"): 250,
    ("Mozambique", "Eswatini"): 100,
}
LOAD_LOOKUP: dict[Country, float] = {
    "South Africa": 42000,
    "Mozambique": 650,
    "Eswatini": 250,
}


# %%
def create_network(countries: list[Country]) -> typsa.Network:
    network = typsa.Network()
    network.add_components(Carrier(name="AC"))
    for country in countries:
        network.add_components(Bus(name=country))
        for tech in POWER_PLANT_P_NOM_LOOKUP[country]:
            network.add_components(
                SimpleGenerator(
                    name=f"{country} {tech}",
                    bus=country,
                    p_nom=POWER_PLANT_P_NOM_LOOKUP[country][tech],
                    marginal_cost=MARGINAL_COST_LOOKUP[tech],
                )
            )
        network.add_components(
            Load(name=f"{country} load", bus=country, p_set=LOAD_LOOKUP[country])
        )
    for (country, other_country), p_nom in TRANSMISSION_LOOKUP.items():
        if country in countries and other_country in countries:
            network.add_components(
                SimpleLink(
                    name=f"{country} - {other_country} link",
                    bus0=country,
                    bus1=other_country,
                    p_nom=p_nom,
                    p_min_pu=-1,
                )
            )
    return network


def report_results(
    optimized_network: (
        typsa.network.OptimizedNetwork[Static]
        | typsa.network.OptimizedNetwork[IntegerSnapshots]
    ),
) -> None:
    print("Generator dispatched power:\n")
    print(optimized_network.dynamic_results.of_all_generators.p.all.T)
    print()
    print("Zone marginal price:\n")
    print(optimized_network.dynamic_results.of_all_buses.marginal_price.all.T)
    if len(optimized_network.links.all) > 0:
        print()
        print("Transmission:\n")
        link_dynamic_results = optimized_network.dynamic_results.of_all_links
        print(
            pd.concat(
                {
                    "power": link_dynamic_results.p0.all.T,
                    "shadow price": link_dynamic_results.mu_lower.all.T,
                },
                axis="columns",
            ).reorder_levels([1, 0], axis="columns")
        )
    if len(optimized_network.storage_units.all) > 0:
        print()
        print("Storage unit:\n")
        storage_unit_dynamic_results = (
            optimized_network.dynamic_results.of_all_storage_units
        )
        print(
            pd.concat(
                {
                    "dispatched power": storage_unit_dynamic_results.p.all,
                    "state of charge": storage_unit_dynamic_results.state_of_charge.all,
                },
                axis="columns",
            ).reorder_levels([1, 0], axis="columns")
        )


# %% [markdown]
# ## Single bidding zone with fixed load, one period

# %% tags=["remove_output"]
optimized_sa_network, _ = create_network(countries=["South Africa"]).optimize()

# %%
report_results(optimized_sa_network)

# %% [markdown]
# ## Three bidding zones connected by transmission, one period

# %% tags=["remove_output"]
optimized_three_country_network, _ = create_network(
    countries=["South Africa", "Mozambique", "Eswatini"]
).optimize()

# %%
report_results(optimized_three_country_network)

# %% [markdown]
# ## Single bidding zone with price-sensitive industrial load, one period

# %% tags=["remove_output"]
sa_network = create_network(countries=[country := "South Africa"])
sa_network.add_components(
    SimpleGenerator(
        name=f"{country} industrial load",
        bus=country,
        p_max_pu=0,
        p_min_pu=-1,
        p_nom=8000,
        marginal_cost=70,
    )
)
optimized_sa_network, _ = sa_network.optimize()

# %%
report_results(optimized_sa_network)

# %% [markdown]
# ## Single bidding zone with fixed load, several periods

# %% tags=["remove_output"]
country: Country = "South Africa"

sa_network = typsa.Network(IntegerSnapshots(range(4), spacing=dt.timedelta(hours=1)))
sa_network.add_components(Carrier(name="AC"))
sa_network.add_components(Bus(name=country))
for tech in POWER_PLANT_P_NOM_LOOKUP[country]:
    sa_network.add_components(
        SimpleGenerator(
            name=f"{country} {tech}",
            bus=country,
            p_nom=POWER_PLANT_P_NOM_LOOKUP[country][tech],
            marginal_cost=MARGINAL_COST_LOOKUP[tech],
            p_max_pu=(
                RangedSeries(pd.Series([0.3, 0.6, 0.4, 0.5])) if tech == "Wind" else 1
            ),
        )
    )
sa_network.add_components(
    Load(
        name=f"{country} load",
        bus=country,
        p_set=RangedSeries(LOAD_LOOKUP[country] + pd.Series([0, 1000, 3000, 4000])),
    )
)

optimized_sa_network, _ = sa_network.optimize()

# %%
report_results(optimized_sa_network)

# %% [markdown]
# ## Single bidding zone with fixed load and storage, several periods

# %% tags=["remove_output"]
sa_network.add_components(
    SimpleStorageUnit(
        name=f"{country} pumped hydro",
        bus=country,
        p_nom=1000,
        max_hours=6,
    )
)
optimized_sa_network, _ = sa_network.optimize()

# %%
report_results(optimized_sa_network)
