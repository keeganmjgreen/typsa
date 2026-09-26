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
# # Newton-Raphson Power Flow
#
# *Adapted from: [PyPSA Examples &ndash; Newton-Raphson Power Flow](https://docs.pypsa.org/latest/examples/minimal-example-pf/)*

# %%
import numpy as np

import typsa
from typsa.components import (
    Bus,
    CustomLineParameters,
    Load,
    SimpleGenerator,
    SimpleLine,
)

# %%
network = typsa.Network()

# %%
N_BUSES = 3

for i in range(N_BUSES):
    network.add_components(Bus(name=f"bus {i}", v_nom=20))

network.buses.all

# %%
for i in range(N_BUSES):
    network.add_components(
        SimpleLine(
            name=f"line {i}",
            bus0=f"bus {i}",
            bus1=f"bus {(i + 1) % N_BUSES}",
            parameters=CustomLineParameters(
                x=0.1,
                r=0.01,
            ),
        )
    )

network.lines.all

# %%
network.add_components(
    SimpleGenerator(name="gen", bus="bus 0", p_set=100, control="PQ")
)

network.generators.all

# %%
network.add_components(Load(name="load", bus="bus 1", p_set=100, q_set=100))

network.loads.all

# %% tags=["remove_output"]
results, _ = network.pf()

# %%
print(results.of_all_lines.p0.all)

# %%
print(np.rad2deg(results.of_all_buses.v_ang.all))

# %%
print(results.of_all_buses.v_mag_pu)
