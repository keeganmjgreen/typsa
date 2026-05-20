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
# # Global Sensitivity Analysis
#
# This example demonstrates how PyPSA can be combined with Global Sensitivity Analysis (GSA) methods using Sobol indices to understand how capital cost uncertainties affect system design and costs. The third-party tool [SALib](https://salib.readthedocs.io) is used for this example. It makes sense to first read the basic SALib [tutorial](https://salib.readthedocs.io/en/latest/user_guide/basics.html) to understand the concepts before diving into this example.

# %% [markdown]
# ## Import Required Libraries
#
# We'll need PyPSA for energy system modelling and SALib for global sensitivity analysis functions. We'll also use multiprocessing to speed up the evaluation of multiple scenarios.

# %%
import logging
import multiprocessing as mp
import warnings
from functools import partial

import matplotlib.pyplot as plt
import numpy as np
from SALib.analyze.sobol import analyze as sobol_analyze
from SALib.sample.sobol import sample as sobol_sample

import pypsa

THREADS = min(mp.cpu_count(), 15)

# Set to True for interaction effects
SECOND = False

# Small number of samples for demo; use 64+ for real analysis
SAMPLES = 8

logging.basicConfig(level=logging.ERROR)
logging.getLogger("linopy").setLevel(logging.ERROR)

warnings.simplefilter(action="ignore", category=FutureWarning)

# %% [markdown]
# ## Create Base PyPSA Model
#
# We will re-use the [model.energy](https://model.energy) style example network. The model is a single-node capacity expansion model with only wind, solar, battery and hydrogen storage to cover a year of hourly demand. To save some computation time, we will sample just every fifth day of the year. Each day is considered at 3-hourly resolution, so we will have 8 snapshots per representative day.

# %%
n = pypsa.examples.model_energy()
selected = n.snapshots.normalize().unique()[::5]
snapshots = n.snapshots[n.snapshots.normalize().isin(selected)]
n.set_snapshots(snapshots)
n.snapshot_weightings[["objective", "generators"]] *= 5

# %% [markdown]
# ## Define Uncertainty Parameters
#
# We specify which technology costs are uncertain, how much they can vary and what distribution to use for sampling. The uncertainties are defined as scaling factors relative to the base investment costs for solar, wind, batteries and electrolysers.

# %%
uncertainty_space = {
    "num_vars": 4,
    "names": ["solar", "wind", "battery", "electrolysis"],
    "bounds": [
        [0.6, 1],
        [0.8, 1],
        [0.6, 1],
        [0.6, 1],
    ],
    "dists": ["unif"] * 4,
}

# %% [markdown]
# ## Generate Sample Points
#
# Sobol sampling creates a systematic set of parameter combinations that efficiently explores the uncertainty space (low-discrepancy series). Each row represents one scenario to simulate.

# %%
samples = sobol_sample(uncertainty_space, SAMPLES, calc_second_order=SECOND)
display(samples[:4])
display(len(samples))


# %% [markdown]
# ## Define Evaluation Function
#
# This function takes the sampled cost scaling factors, applies them to the network, runs optimization, and extracts the total system cost and optimal capacities.

# %%
def evaluate(
    s: np.ndarray, n: pypsa.Network
) -> tuple[float, float, float, float, float]:
    """Optimize with given scaling factors and evaluate system costs and capacities."""
    n_sim = n.copy()

    attr = "capital_cost"
    n_sim.generators.loc["solar", attr] = s[0] * n.generators.loc["solar", attr]
    n_sim.generators.loc["wind", attr] = s[1] * n.generators.loc["wind", attr]
    n_sim.storage_units.loc["battery storage", attr] = (
        s[2] * n.storage_units.loc["battery storage", attr]
    )
    n_sim.links.loc["electrolysis", attr] = s[3] * n.links.loc["electrolysis", attr]

    n_sim.optimize(solver_name="gurobi")

    tsc = (n_sim.statistics.opex().sum() + n_sim.statistics.capex().sum()) / 1e9
    solar = n_sim.generators.p_nom_opt["solar"] / 1e3
    wind = n_sim.generators.p_nom_opt["wind"] / 1e3
    battery = n_sim.storage_units.p_nom_opt["battery storage"] / 1e3
    electrolysis = n_sim.links.p_nom_opt["electrolysis"] / 1e3

    return tsc, solar, wind, battery, electrolysis


# %% [markdown]
# ## Run Sensitivity Analysis
#
# We use parallel processing to evaluate all sample scenarios simultaneously, significantly reducing computation time. Each simulation optimizes the energy system with different cost assumptions and returns the total system cost and optimal capacities.

# %%
with mp.Pool(processes=THREADS) as pool:
    func = partial(evaluate, n=n)
    results = np.array(pool.map(func, samples))
display(results[:4])

# %% [markdown]
# ## Visualize Sensitivity Indices
#
# Sobol analysis calculates sensitivity indices showing how much each technology's cost uncertainty contributes to variability in system outcomes (i.e. total system cost and expanded capacities). The larger the index, the more impact that technology's cost has on the outcome. First-order indices show direct effects. Error bars indicate 95% confidence intervals. Note that for `SAMPLES = 16`, the confidence intervals may be quite large, so larger sample sizes are recommended for more reliable results.

# %%
outputs = ["Total Cost", "Solar", "Wind", "Battery", "Electrolysis"]
for i, output in enumerate(outputs):
    sobol_analyze(uncertainty_space, results[:, i], calc_second_order=SECOND).plot()
    plt.gcf().suptitle(f"{output} Sensitivity")

# %% [markdown]
# These illustrative results show that solar and battery costs have the largest impact on total system cost.
# The deployment of solar also substantially depends on the cost of batteries (next to its own cost).
#
# For more global sensitivity analysis functions, like the [Method of Morris](https://en.wikipedia.org/wiki/Morris_method), see the [SALib documentation](https://salib.readthedocs.io/en/latest/).
#
# ## References
#
# - Herman and Usher (2017). [SALib: An open-source Python library for Sensitivity Analysis](https://doi.org/10.21105/joss.00097), Journal of Open Source Software (JOSS).
#
# - Usher et al. (2023), [Global sensitivity analysis to enhance the transparency and rigour of energy system optimisation modelling](https://doi.org/10.12688/openreseurope.15461.1), Open Research Europe.
#
# - Tröndle et al. (2020), [Trade-Offs between Geographic Scale, Cost, and Infrastructure Requirements for Fully Renewable Electricity in Europe](https://doi.org/10.1016/j.joule.2020.07.018), Joule.
#
# - Neumann et al. (2023), [Broad ranges of investment configurations for renewable power systems, robust to cost uncertainty and near-optimality](https://doi.org/10.1016/j.isci.2023.106702), iScience.
#
#
