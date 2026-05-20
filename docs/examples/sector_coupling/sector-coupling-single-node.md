```
# General notebook settings
import logging
import warnings

import pypsa

warnings.filterwarnings("error", category=DeprecationWarning)
logging.getLogger("gurobipy").propagate = False
pypsa.options.params.optimize.log_to_console = False
```

# Single Node Sector Coupling


```
import matplotlib.pyplot as plt
import pandas as pd

import pypsa

plt.style.use("bmh")
```

## Previous Capacity Expansion Model

To explore sector-coupling options with PyPSA, let's load the [capacity expansion model we built for the electricity system](capacity-expansion-planning-single-node.ipynb) and add sector-coupling technologies and demands on top. This example has single node for Germany and 4-hourly temporal resolution for a year. It has wind and solar solar generation, an OCGT generator as well as battery and hydrogen storage to supply a fixed electricity demand.

Some sector-coupling technologies have multiple ouputs (e.g. CHP plants producing heat and power). PyPSA can automatically handle links have more than one input (`bus0`)
and/or output (i.e. `bus1`, `bus2`, `bus3`) with a given efficieny (`efficiency`, `efficiency2`, `efficiency3`).

Alternatively, such multi-port components can also be modelled with the `Process` component, which uses `rate0`, `rate1`, `rate2`, ... instead of `efficiency`, `efficiency2`, ... to determine the energy flow at each port. The sign convention is: negative rates consume, positive rates produce. Setting a rate to `1` or `-1` defines the reference bus. See the [Process documentation](../user-guide/components/processes.md) for details.


```
n = pypsa.Network(
    "https://tubcloud.tu-berlin.de/s/pzytNg9gtkgPpXc/download/network-cem.nc"
)
n
```

## Hydrogen Production

The following example shows how to model the components of hydrogen storage separately, i.e. electrolysis, fuel cell and storage.

First, let's remove the simplified hydrogen storage representation:


```
n.remove("StorageUnit", "hydrogen storage underground")
```

Add a separate `Bus` for the hydrogen energy carrier:


```
n.add("Bus", "hydrogen")
```

Add a `Link` for the hydrogen electrolysis (Process equivalent: `rate0=-1, rate1=0.7`):


```
n.add(
    "Link",
    "electrolysis",
    bus0="electricity",
    bus1="hydrogen",
    carrier="electrolysis",
    p_nom_extendable=True,
    efficiency=0.7,
    capital_cost=50e3,  # €/MW/a
)
```

Add a `Link` for the fuel cell which reconverts hydrogen to electricity (Process equivalent: `rate0=-1, rate1=0.5`):


```
n.add(
    "Link",
    "fuel cell",
    bus0="hydrogen",
    bus1="electricity",
    carrier="fuel cell",
    p_nom_extendable=True,
    efficiency=0.5,
    capital_cost=120e3,  # €/MW/a
)
```

Add a `Store` for the hydrogen storage:


```
n.add(
    "Store",
    "hydrogen storage",
    bus="hydrogen",
    carrier="hydrogen storage",
    capital_cost=140,  # €/MWh/a
    e_nom_extendable=True,
    e_cyclic=True,  # cyclic state of charge
)
```

We can also add a hydrogen demand to the hydrogen bus.

In the example below, we add a constant hydrogen demand the size of the electricity demand.


```
p_set = n.loads_t.p_set["demand"].mean()

n.add("Load", "hydrogen demand", bus="hydrogen", carrier="hydrogen", p_set=p_set)  # MW

p_set
```

## Heat Demand

For the heat demand, we create another bus and connect a load with the heat demand time series to it:


```
n.add("Bus", "heat")

url = "https://tubcloud.tu-berlin.de/s/mSkHERH8fJCKNXx/download/heat-load-example.csv"
p_set = pd.read_csv(url, index_col=0, parse_dates=True).squeeze()

n.add("Load", "heat demand", carrier="heat", bus="heat", p_set=p_set)

n.loads_t.p_set.div(1e3).plot(figsize=(12, 4), ylabel="GW")
```

## Heat pumps

To model heat pumps, first we have to calculate the **coefficient of performance (COP)** profile based on the temperature profile of the heat source.

In the example below, we calculate the COP for an air-sourced heat pump with a sink temperature of 55° C and a population-weighted ambient temperature profile for Germany.

The heat pump performance is given by the following function:

$$
COP(\Delta T) = 6.81 - 0.121 \Delta T + 0.00063^\Delta T^2
$$
where $\Delta T = T_{sink} - T_{source}$.


```
def cop(t_source, t_sink=55):
    delta_t = t_sink - t_source
    return 6.81 - 0.121 * delta_t + 0.000630 * delta_t**2


url = "https://tubcloud.tu-berlin.de/s/S4jRAQMP5Te96jW/download/ninja_weather_country_DE_merra-2_population_weighted.csv"
temp = pd.read_csv(url, skiprows=2, index_col=0, parse_dates=True).loc[
    "2015", "temperature"
][::4]

cop(temp).plot(figsize=(10, 2), ylabel="COP");
```


```
plt.scatter(temp, cop(temp))
plt.xlabel("temperature [°C]")
plt.ylabel("COP [-]")
```

Once we have calculated the heat pump coefficient of performance, we can add the heat pump to the network as a `Link`. We use the parameter `efficiency` to incorporate the COP (Process equivalent: `rate0=-1, rate1=cop(temp)`).


```
n.add(
    "Link",
    "heat pump",
    carrier="heat pump",
    bus0="electricity",
    bus1="heat",
    efficiency=cop(temp),
    p_nom_extendable=True,
    capital_cost=3e5,  # €/MWe/a
)
```

Let's also add a resistive heater as backup technology (Process equivalent: `rate0=-1, rate1=0.9`):


```
n.add(
    "Link",
    "resistive heater",
    carrier="resistive heater",
    bus0="electricity",
    bus1="heat",
    efficiency=0.9,
    capital_cost=1e4,  # €/MWe/a
    p_nom_extendable=True,
)
```

## Combined Heat-and-Power (CHP)

In the following, we are going to add gas-fired combined heat-and-power plants (CHPs). Today, these would use fossil gas, but in the example below we assume green methane with relatively high marginal costs. Since we have no other net emission technology, we can remove the CO$_2$ limit.


```
n.remove("GlobalConstraint", "CO2Limit")
```

Then, we explicitly represent the energy carrier gas:


```
n.add("Bus", "gas", carrier="gas")
```

And add a `Store` of gas, which can be depleted (up to 100 TWh) with fuel costs of 150 €/MWh.


```
n.add(
    "Store",
    "gas storage",
    carrier="gas storage",
    e_initial=100e6,  # MWh
    e_nom=100e6,  # MWh
    bus="gas",
    marginal_cost=150,  # €/MWh_th
)
```

When we do this, we have to model the OCGT power plant as link which converts gas to electricity, not as generator (Process equivalent: `rate0=-1, rate1=0.4`).


```
n.remove("Generator", "OCGT")
```


```
n.add(
    "Link",
    "OCGT",
    bus0="gas",
    bus1="electricity",
    carrier="OCGT",
    p_nom_extendable=True,
    capital_cost=20000,  # €/MW/a
    efficiency=0.4,
)
```

Next, we are going to add a combined heat-and-power (CHP) plant with fixed heat-power ratio (i.e. backpressure operation).


```
n.add(
    "Link",
    "CHP",
    bus0="gas",
    bus1="electricity",
    bus2="heat",
    carrier="CHP",
    p_nom_extendable=True,
    capital_cost=40000,
    efficiency=0.4,
    efficiency2=0.4,
)
```

## Electric Vehicles

To model electric vehicles, we first create another bus for the electric vehicles.


```
n.add("Bus", "EV", carrier="EV")
```

Then, we can attach the electricity consumption of electric vehicles to this bus:


```
url = "https://tubcloud.tu-berlin.de/s/9r5bMSbzzQiqG7H/download/electric-vehicle-profile-example.csv"
p_set = pd.read_csv(url, index_col=0, parse_dates=True).squeeze()

n.add("Load", "EVa demand", bus="EV", carrier="EV demand", p_set=p_set)

p_set.loc["2015-01-01"].div(1e3).plot(figsize=(4, 4), ylabel="GW")
```

Let's have a quick look at how the heat, electricity, constant hydrogen and electric vehicle demands relate to each other:


```
n.loads_t.p_set.div(1e3).plot(figsize=(10, 3), ylabel="GW")
plt.axhline(
    n.loads.loc["hydrogen demand", "p_set"] / 1e3, label="hydrogen demand", color="m"
)
plt.legend()
```

The electric vehicles can only be charged when they are plugged-in. Below we load an availability profile
telling us what share of electric vehicles is plugged-in **at home** -- we only assume home charging in this example.


```
url = "https://tubcloud.tu-berlin.de/s/E3PBWPfYaWwCq7a/download/electric-vehicle-availability-example.csv"
availability_profile = pd.read_csv(url, index_col=0, parse_dates=True).squeeze()

availability_profile.loc["2015-01-01"].plot(ylim=(0, 1))
```

Then, we can add a link for the electric vehicle charger using assumption about the number of EVs and their charging rates.


```
number_cars = 40e6  #  number of EV cars
bev_charger_rate = 0.011  # 3-phase EV charger with 11 kW
p_nom = number_cars * bev_charger_rate

n.add(
    "Link",
    "EV charger",
    bus0="electricity",
    bus1="EV",
    p_nom=p_nom,
    carrier="EV charger",
    p_max_pu=availability_profile,
    efficiency=0.9,
)
```

We can also allow vehicle-to-grid operation (i.e. electric vehicles inject power into the grid):


```
n.add(
    "Link",
    "V2G",
    bus0="EV",
    bus1="electricity",
    p_nom=p_nom,
    carrier="V2G",
    p_max_pu=availability_profile,
    efficiency=0.9,
)
```

The demand-side management potential we model as a store. This is not unlike a battery storage, but we impose additional constraints on when the store needs to be charged to a certain level (e.g. 75% full every morning).


```
bev_energy = 0.05  # average battery size of EV in MWh
bev_dsm_participants = 0.5  # share of cars that do smart charging

e_nom = number_cars * bev_energy * bev_dsm_participants

url = "https://tubcloud.tu-berlin.de/s/K62yACBRTrxLTia/download/dsm-profile-example.csv"
dsm_profile = (
    pd.read_csv(url, index_col=0, parse_dates=True).squeeze().shift(2, fill_value=0)
)

dsm_profile.loc["2015-01-01"].plot(figsize=(5, 2), ylim=(0, 1))
```


```
n.add(
    "Store",
    "EV DSM",
    bus="EV",
    carrier="EV battery",
    e_cyclic=True,  # state of charge at beginning = state of charge at the end
    e_nom=e_nom,
    e_min_pu=dsm_profile.loc[n.snapshots],
)
```

Then, we can solve the fully sector-coupled model altogether including electricity, passenger transport, hydrogen and heating.


```
n.optimize()
```


```
n.statistics()
```


```
n.statistics.capex().div(1e9).sort_values().dropna().plot.bar(
    ylabel="bn€/a", cmap="tab20c", figsize=(7, 3)
)
```
