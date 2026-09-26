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
# # Unit Commitment
#
# *Adapted from: [PyPSA Examples &ndash; Unit Commitment](https://docs.pypsa.org/latest/examples/unit-commitment/)*

# %%
import datetime as dt

import pandas as pd

import typsa
from typsa.components import (
    Bus,
    CommittableGenerator,
    ExtendableGenerator,
    Load,
    SimpleGenerator,
)
from typsa.time_variation import IntegerSnapshots, RangedSeries


# %%
def create_network(
    coal_plant: SimpleGenerator | ExtendableGenerator,
    gas_plant: SimpleGenerator | ExtendableGenerator,
    load: list[int],
) -> typsa.Network[IntegerSnapshots]:
    network = typsa.Network(
        IntegerSnapshots(range(len(load)), spacing=dt.timedelta(hours=1))
    )

    network.add_components(bus := Bus(name="bus"))
    network.add_components(coal_plant, gas_plant)
    network.add_components(
        Load(name="load", bus=bus.name, p_set=RangedSeries(pd.Series(load)))
    )
    return network


def report_results(
    optimized_network: typsa.network.OptimizedNetwork[IntegerSnapshots],
) -> None:
    dynamic_results = optimized_network.dynamic_results
    print(
        pd.concat(
            {
                "Generator dispatched power": dynamic_results.of_all_generators.p.all,
                "Committable generator status": dynamic_results.of_committable_generators.status.all.astype(
                    bool
                ),
            },
            axis="columns",
        )
    )


# %% [markdown]
# ## Minimum Part Load

# %% tags=["remove_output"]
optimized_network, _ = create_network(
    CommittableGenerator(
        name="coal",
        bus="bus",
        p_min_pu=0.3,
        marginal_cost=20,
        p_nom=10_000,
    ),
    CommittableGenerator(
        name="gas",
        bus="bus",
        p_min_pu=0.1,
        marginal_cost=70,
        p_nom=1_000,
    ),
    load=[4_000, 6_000, 5_000, 800],
).optimize()

# %%
report_results(optimized_network)

# %% [markdown]
# ## Minimum Up Time

# %% tags=["remove_output"]
optimized_network, _ = create_network(
    CommittableGenerator(
        name="coal",
        bus="bus",
        p_min_pu=0.3,
        marginal_cost=20,
        p_nom=10_000,
    ),
    CommittableGenerator(
        name="gas",
        bus="bus",
        p_min_pu=0.1,
        marginal_cost=70,
        p_nom=1_000,
        up_time_before=0,
        min_up_time=3,
    ),
    load=[4_000, 800, 5_000, 3_000],
).optimize()

# %%
report_results(optimized_network)

# %% [markdown]
# ## Minimum Down Time

# %% tags=["remove_output"]
optimized_network, _ = create_network(
    CommittableGenerator(
        name="coal",
        bus="bus",
        p_min_pu=0.3,
        marginal_cost=20,
        p_nom=10_000,
        min_down_time=2,
        down_time_before=1,
    ),
    CommittableGenerator(
        name="gas",
        bus="bus",
        p_min_pu=0.1,
        marginal_cost=70,
        p_nom=4_000,
    ),
    load=[3_000, 800, 3_000, 8_000],
).optimize()

# %%
report_results(optimized_network)

# %% [markdown]
# ## Start Up and Shut Down Costs

# %% tags=["remove_output"]
optimized_network, _ = create_network(
    CommittableGenerator(
        name="coal",
        bus="bus",
        p_min_pu=0.3,
        marginal_cost=20,
        p_nom=10_000,
        start_up_cost=5_000,
        min_down_time=2,
    ),
    CommittableGenerator(
        name="gas",
        bus="bus",
        p_min_pu=0.1,
        marginal_cost=70,
        p_nom=4_000,
        shut_down_cost=25,
    ),
    load=[3_000, 800, 3_000, 8_000],
).optimize()

# %%
report_results(optimized_network)

# %% [markdown]
# ## Ramp Rate Limits

# %% tags=["remove_output"]
optimized_network, _ = create_network(
    SimpleGenerator(
        name="coal",
        bus="bus",
        marginal_cost=20,
        ramp_limit_up=0.1,
        ramp_limit_down=0.2,
        p_nom=10_000,
    ),
    SimpleGenerator(
        name="gas",
        bus="bus",
        marginal_cost=70,
        p_nom=4_000,
    ),
    load=[4_000, 7_000, 7_000, 7_000, 7_000, 3_000],
).optimize()

# %%
report_results(optimized_network)

# %% tags=["remove_output"]
optimized_network, _ = create_network(
    extendable_coal_plant := ExtendableGenerator(
        name="coal",
        bus="bus",
        marginal_cost=20,
        ramp_limit_up=0.1,
        ramp_limit_down=0.2,
        capital_cost=100,
    ),
    SimpleGenerator(
        name="gas",
        bus="bus",
        marginal_cost=70,
        p_nom=4_000,
    ),
    load=[4_000, 7_000, 7_000, 7_000, 7_000, 3_000],
).optimize()

# %%
optimized_network.static_results.capacities.generators.all["coal"]

# %%
report_results(optimized_network)

# %% tags=["remove_output"]
optimized_network, _ = create_network(
    CommittableGenerator(
        name="coal",
        bus="bus",
        p_min_pu=0.05,
        ramp_limit_up=0.2,
        ramp_limit_down=0.25,
        p_nom=10_000,
        ramp_limit_start_up=0.1,
        ramp_limit_shut_down=0.15,
    ),
    SimpleGenerator(
        name="gas",
        bus="bus",
        marginal_cost=70,
        p_nom=10_000,
    ),
    load=[0, 200, 7_000, 7_000, 7_000, 2_000, 0],
).optimize()

# %%
report_results(optimized_network)

# %% [markdown]
# ## Rolling Horizon

# %% tags=["remove_output"]
load = [4_000, 5_000, 700, 800, 4_000] * 6
optimized_network, _ = create_network(
    CommittableGenerator(
        name="coal",
        bus="bus",
        p_min_pu=0.3,
        marginal_cost=20,
        ramp_limit_up=1,
        ramp_limit_down=1,
        p_nom=10_000,
        start_up_cost=200,
        shut_down_cost=150,
        min_up_time=3,
        min_down_time=2,
        up_time_before=1,
        ramp_limit_start_up=1,
        ramp_limit_shut_down=1,
    ),
    CommittableGenerator(
        name="gas",
        bus="bus",
        marginal_cost=70,
        p_min_pu=0.1,
        p_nom=1_000,
        start_up_cost=50,
        shut_down_cost=20,
        min_up_time=3,
        up_time_before=2,
    ),
    load=load,
).optimize(horizon=5, overlap=2)

# %%
print(
    pd.concat(
        {
            "Generator dispatched power": optimized_network.dynamic_results.of_all_generators.p.all,
            "Committable generator status": optimized_network.dynamic_results.of_committable_generators.status.all.astype(
                bool
            ),
        },
        axis="columns",
    )
)
