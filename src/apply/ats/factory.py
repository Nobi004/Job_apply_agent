"""ATS Adapter Factory.

Returns the correct adapter for a given ATS type.
"""
from typing import Optional

from .types import ATSType
from .base import BaseATSAdapter
from .greenhouse import GreenhouseAdapter
from .lever import LeverAdapter


_ADAPTERS = {
    ATSType.GREENHOUSE: GreenhouseAdapter,
    ATSType.LEVER: LeverAdapter,
}


def get_adapter(ats_type: ATSType) -> Optional[BaseATSAdapter]:
    """
    Get the adapter for a specific ATS type.

    Args:
        ats_type: The detected ATS type.

    Returns:
        Adapter instance, or None if not supported.
    """
    adapter_class = _ADAPTERS.get(ats_type)
    if adapter_class:
        return adapter_class()
    return None


def get_supported_types() -> list:
    """Return list of supported ATS types."""
    return list(_ADAPTERS.keys())
