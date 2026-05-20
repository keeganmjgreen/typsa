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

# %% tags=["injected-warnings", "hide-cell"]
# General notebook settings
import logging
import warnings

import pypsa

warnings.filterwarnings("error", category=DeprecationWarning)
logging.getLogger("gurobipy").propagate = False
pypsa.options.params.optimize.log_to_console = False

# %% [markdown]
# # Redispatch Example
#
# In this example, we compare a 2-stage market with an initial market clearing in two bidding zones with flow-based market coupling and a subsequent redispatch market (incl. curtailment) to an idealised nodal pricing scheme.

# %% jupyter={"outputs_hidden": false}
import cartopy.crs as ccrs
import matplotlib.pyplot as plt

import pypsa

# %% [markdown] jupyter={"outputs_hidden": false}
# ## Load example network

# %% jupyter={"outputs_hidden": false}
o = pypsa.examples.scigrid_de()
o.lines.s_max_pu = 0.7
o.lines.loc[["316", "527", "602"], "s_nom"] = 1715
o.set_snapshots([o.snapshots[12]])

# %%
n = o.copy()  # for redispatch model
m = o.copy()  # for market model

# %%
o.plot();

# %% [markdown]
# ## Solve original nodal market model `o`

# %% [markdown]
# First, let us solve a nodal market using the original model `o`:

# %%
o.optimize()

# %% [markdown]
# Costs are 301 k€.

# %% [markdown]
# ## Build market model `m` with two bidding zones

# %% [markdown]
# For this example, we split the German transmission network into two market zones at latitude 51 degrees.
#
# You can build any other market zones by providing an alternative mapping from bus to zone. 

# %%
zones = (n.buses.y > 51).map(lambda x: "North" if x else "South")

# %% [markdown]
# Next, we assign this mapping to the market model `m`.
#
# We re-assign the buses of all generators and loads, and remove all transmission lines within each bidding zone.
#
# Here, we assume that the bidding zones are coupled through the transmission lines that connect them.

# %%
for c in m.components:
    if c.name not in m.one_port_components:
        continue
    c.static.bus = c.static.bus.map(zones)

for c in m.components:
    if c.name not in m.branch_components:
        continue
    c.static.bus0 = c.static.bus0.map(zones)
    c.static.bus1 = c.static.bus1.map(zones)
    internal = c.static.bus0 == c.static.bus1
    m.remove(c.name, c.static.loc[internal].index)

m.remove("Bus", m.buses.index)
m.add("Bus", ["North", "South"]);

# %% [markdown]
# Now, we can solve the coupled market with two bidding zones.

# %%
m.optimize()

# %% [markdown]
# Costs are 214 k€, which is much lower than the 301 k€ of the nodal market.
#
# This is because network restrictions apart from the North/South division are not taken into account yet.

# %% [markdown]
# We can look at the market clearing prices of each zone:

# %%
m.buses_t.marginal_price

# %% [markdown]
# ## Build redispatch model `n`

# %% [markdown]
# Next, based on the market outcome with two bidding zones `m`, we build a secondary redispatch market `n` that rectifies transmission constraints through curtailment and ramping up/down thermal generators.
#
# First, we fix the dispatch of generators to the results from the market simulation. (For simplicity, this example disregards storage units.)

# %%
p = m.generators_t.p / m.generators.p_nom
n.generators_t.p_min_pu = p
n.generators_t.p_max_pu = p

# %% [markdown]
# Then, we add generators bidding into redispatch market using the following assumptions:
#
# * All generators can reduce their dispatch to zero. This includes also curtailment of renewables.
# * All generators can increase their dispatch to their available/nominal capacity.
# * No changes to the marginal costs, i.e. reducing dispatch lowers costs.
#
# With these settings, the 2-stage market should result in the same cost as the nodal market.

# %%
g_up = n.generators.copy()
g_down = n.generators.copy()

g_up.index = g_up.index.map(lambda x: x + " ramp up")
g_down.index = g_down.index.map(lambda x: x + " ramp down")

up = (
    m.get_switchable_as_dense("Generator", "p_max_pu") * m.generators.p_nom
    - m.generators_t.p
).clip(0) / m.generators.p_nom
down = -m.generators_t.p / m.generators.p_nom

up.columns = up.columns.map(lambda x: x + " ramp up")
down.columns = down.columns.map(lambda x: x + " ramp down")

n.add("Generator", g_up.index, p_max_pu=up, **g_up.drop("p_max_pu", axis=1))

n.add(
    "Generator",
    g_down.index,
    p_min_pu=down,
    p_max_pu=0,
    **g_down.drop(["p_max_pu", "p_min_pu"], axis=1),
);

# %% [markdown]
# Now, let's solve the redispatch market:

# %%
n.optimize()

# %% [markdown]
# And, as expected, the costs are the same as for the nodal market: 301 k€.

# %% [markdown]
# Now, we can plot both the market results of the 2 bidding zone market and the redispatch results:

# %%
fig, axs = plt.subplots(
    1, 3, figsize=(20, 10), subplot_kw={"projection": ccrs.AlbersEqualArea()}
)

market = (
    n.generators_t.p[m.generators.index]
    .T.squeeze()
    .groupby(n.generators.bus)
    .sum()
    .div(2e4)
)
n.plot(ax=axs[0], bus_size=market, title="2 bidding zones market simulation")

redispatch_up = (
    n.generators_t.p.filter(like="ramp up")
    .T.squeeze()
    .groupby(n.generators.bus)
    .sum()
    .div(2e4)
)
n.plot(ax=axs[1], bus_size=redispatch_up, bus_color="blue", title="Redispatch: ramp up")

redispatch_down = (
    n.generators_t.p.filter(like="ramp down")
    .T.squeeze()
    .groupby(n.generators.bus)
    .sum()
    .div(-2e4)
)
n.plot(
    ax=axs[2],
    bus_size=redispatch_down,
    bus_color="red",
    title="Redispatch: ramp down / curtail",
);

# %% [markdown]
# We can also read out the final dispatch of each generator:

# %%
grouper = n.generators.index.str.split(" ramp", expand=True).get_level_values(0)

n.generators_t.p.T.groupby(grouper).sum().squeeze()

# %% [markdown]
# ## Changing bidding strategies in redispatch market

# %% [markdown]
# We can also formulate other bidding strategies or compensation mechanisms for the redispatch market.

# %% [markdown]
# For example, that ramping up a generator is twice as expensive.

# %%
n.generators.loc[n.generators.index.str.contains("ramp up"), "marginal_cost"] *= 2

# %% [markdown]
# Or that generators need to be compensated for curtailing them or ramping them down at 50% of their marginal cost.

# %%
n.generators.loc[n.generators.index.str.contains("ramp down"), "marginal_cost"] *= -0.5

# %% [markdown]
# In this way, the outcome should be more expensive than the ideal nodal market:

# %%
n.optimize()

# %% [markdown]
# Costs are now 502 k€ compared to 301 k€.
