from typing import Any, ClassVar

from pydantic import BaseModel


class Secants(BaseModel):
    MODE: ClassVar[str] = "secants"

    atol: float
    """Absolute tolerance."""
    rtol: float
    """Relative tolerance."""
    max_segments: int
    """Maximum number of segments."""


class Tangents(BaseModel):
    MODE: ClassVar[str] = "tangents"

    segments: int
    """Number of segments."""


type TransmissionLossModel = Secants | Tangents


def typsa_transmission_loss_model_to_pypsa(
    transmission_losses: bool | TransmissionLossModel,
) -> bool | dict[str, Any]:
    """Convert the `transmission_losses` argument of TyPSA's optimization methods to the
    format `pypsa.Network.optimize` expects."""
    if isinstance(transmission_losses, bool):
        return transmission_losses
    return {
        "mode": transmission_losses.MODE,
        **transmission_losses.model_dump(),
    }
