from typing import overload

import pandas as pd
import pypsa


@overload
def annuity(discount_rate: float, lifetime: float) -> float: ...
@overload
def annuity(discount_rate: pd.Series, lifetime: float) -> pd.Series: ...
@overload
def annuity(discount_rate: float, lifetime: pd.Series) -> pd.Series: ...
@overload
def annuity(discount_rate: pd.Series, lifetime: pd.Series) -> pd.Series: ...


def annuity(
    discount_rate: float | pd.Series, lifetime: float | pd.Series
) -> float | pd.Series:
    return pypsa.costs.annuity(discount_rate=discount_rate, lifetime=lifetime)
