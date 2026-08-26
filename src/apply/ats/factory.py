"""ATS Adapter Factory.

Returns the correct adapter for a given ATS type.
"""
from typing import Optional

from .types import ATSType
from .base import BaseATSAdapter
from .greenhouse import GreenhouseAdapter
from .lever import LeverAdapter
from .ashby import AshbyAdapter
from .workday import WorkdayAdapter
from .smartrecruiters import SmartRecruitersAdapter
from .icims import ICIMSAdapter


_ADAPTERS = {
    ATSType.GREENHOUSE: GreenhouseAdapter,
    ATSType.LEVER: LeverAdapter,
    ATSType.ASHBY: AshbyAdapter,
    ATSType.WORKDAY: WorkdayAdapter,
    ATSType.SMARTRECRUITERS: SmartRecruitersAdapter,
    ATSType.ICIMS: ICIMSAdapter,
}


def get_adapter(ats_type: ATSType) -> Optional[BaseATSAdapter]:
    adapter_class = _ADAPTERS.get(ats_type)
    if adapter_class:
        return adapter_class()
    return None


def get_supported_types() -> list:
    return list(_ADAPTERS.keys())
