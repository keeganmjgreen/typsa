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
# # Newton-Raphson Power Flow
#
# In this example, we are going to create a network with three nodes, three lines, one load, and one generator with given setpoints. We then solve the non-linear power flow equations using the Newton-Raphson method applied in `n.pf()`.

# %%
import numpy as np

import pypsa

n = pypsa.Network()

N_BUSES = 3

# %% [markdown]
# Add three buses:

# %%
for i in range(N_BUSES):
    n.add("Bus", f"My bus {i}", v_nom=20)

n.buses

# %% [markdown]
# Add three lines in a ring

# %%
for i in range(N_BUSES):
    n.add(
        "Line",
        f"My line {i}",
        bus0=f"My bus {i}",
        bus1=f"My bus {(i + 1) % N_BUSES}",
        x=0.1,
        r=0.01,
    )

n.lines

# %% [markdown]
# Add a generator at bus 0

# %%
n.add("Generator", "My gen", bus="My bus 0", p_set=100, control="PQ")

n.generators

# %% [markdown]
# Add a load at bus 1

# %%
n.add("Load", "My load", bus="My bus 1", p_set=100, q_set=100)

n.loads

# %% [markdown]
# Do a Newton-Raphson power flow

# %%
n.pf()

# %% [markdown]
# Alright, it converged! Now, what is the active power flow on the lines?

# %%
n.lines_t.p0

# %% [markdown]
# ...and what are the voltage angles on the buses?

# %%
n.buses_t.v_ang * 180 / np.pi

# %% [markdown]
# ...and their mangitudes?

# %%
n.buses_t.v_mag_pu
