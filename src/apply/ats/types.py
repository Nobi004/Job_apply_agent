"""ATS type definitions."""

from enum import Enum


class ATSType(Enum):
    """Supported Applicant Tracking Systems."""

    GREENHOUSE = "greenhouse"
    LEVER = "lever"
    ASHBY = "ashby"
    WORKDAY = "workday"
    SMARTRECRUITERS = "smartrecruiters"
    ICIMS = "icims"
    SUCCESSFACTORS = "successfactors"
    LINKEDIN = "linkedin"
    UNKNOWN = "unknown"
