"""ATS Adapter Factory.

Returns the correct adapter for a given ATS type.
"""

from typing import Optional

from .ashby import AshbyAdapter
from .base import BaseATSAdapter
from .greenhouse import GreenhouseAdapter
from .icims import ICIMSAdapter
from .lever import LeverAdapter
from .smartrecruiters import SmartRecruitersAdapter
from .types import ATSType
from .workday import WorkdayAdapter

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
        return adapter_class()  # type: ignore[abstract]
    return None


def get_supported_types() -> list:
    return list(_ADAPTERS.keys())
