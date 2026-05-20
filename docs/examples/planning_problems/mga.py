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
# # Modelling to Generate Alternatives

# %% [markdown]
# In this example, we apply MGA ('modelling to generate alternatives') to a single node capacity expansion model in the style of [model.energy](https://model.energy).
#
# The MGA algorithm, which can be called with `n.optimize.optimize_mga()`, tries to minimize or maximize investment or dispatch in (groups of) technologies within a set cost budget.
#
# For instance, it can be used to minimize the amount of wind capacity while keeping costs within 5% of the cost-optimal solution in terms of system costs.
#
# See also [model.energy](https://model.energy) and [Neumann and Brown (2021)](https://doi.org/10.1016/j.epsr.2020.106690) which uses PyPSA for MGA-type analysis.

# %% jp-MarkdownHeadingCollapsed=true
import pandas as pd

import pypsa

# %% [markdown]
# ## Find cost-optimal solution
#
# Running MGA requires knowledge of what the total system costs are in the optimum. So first, we need to solve for the cost-optimal solution.

# %%
n = pypsa.examples.model_energy()
n.optimize()
n.statistics.capex().sum() + n.statistics.opex().sum()

# %% [markdown]
# ## Extract cost-optimal results

# %% [markdown]
# Optimal total system cost by technology:

# %%
tsc = (
    pd.concat([n.statistics.capex(), n.statistics.opex()], axis=1).sum(axis=1).div(1e9)
)
optimal_cost = tsc.sum()
tsc

# %% [markdown]
# The optimised capacities in GW (GWh for `Store` component):

# %%
n.statistics.optimal_capacity().div(1e3)

# %% [markdown]
# Energy balances on electricity side (in TWh):

# %%
n.statistics.energy_balance(bus_carrier="electricity").sort_values().div(1e6)

# %% [markdown]
# Energy balances plot as time series (in MW):

# %%
n.statistics.energy_balance.plot.area(linewidth=0, bus_carrier="electricity")

# %% [markdown]
# ## Find lowest wind capacity within 5% cost slack

# %% [markdown]
# The function `n.optimize.optimize_mga` takes three main arguments:
# 1. The `slack` for the allowed relative cost deviation from the cost-optimum (0.05 corresponds to 5%).
# 2. A dictionary of weights for defining the new objective function. The first level defines the component (e.g. "Generator"), the second level defines the optimisation variable (e.g. `p_nom` for investment), and the third level defines the component name (e.g. from `n.generators.index`).
# 3. The `sense`, noting whether to minimizes ("min") or maximize ("max") the new objective.

# %%
weights = {"Generator": {"p_nom": {"wind": 1}}}
n.optimize.optimize_mga(slack=0.05, weights=weights, sense="min")

# %% [markdown]
# The breakdown of total system costs shifts from wind towards more solar.

# %%
tsc = (
    pd.concat([n.statistics.capex(), n.statistics.opex()], axis=1).sum(axis=1).div(1e9)
)
tsc

# %% [markdown]
# Up to numeric differences, it is 5% more expensive overall:

# %%
optimal_cost * 1.05

# %%
tsc.sum()

# %% [markdown]
# Overall, the wind capacity is cut by roughly a third:

# %%
n.statistics.optimal_capacity().div(1e3)

# %% [markdown]
# This is also evident in the energy balance:

# %%
n.statistics.energy_balance(bus_carrier="electricity").sort_values().div(1e6)

# %% [markdown]
# And also recognizable in the energy balance time series plots:

# %%
n.statistics.energy_balance.plot.area(linewidth=0, bus_carrier="electricity")
