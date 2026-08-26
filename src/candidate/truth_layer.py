import enum


class TruthLevel(enum.Enum):
    """Verification level for candidate evidence.

    Every claim in a generated document must trace back to one of these levels.
    The system must never generate content at VERIFIED level — that requires
    user confirmation.
    """

    VERIFIED = "verified"  # User has confirmed this is accurate
    USER_PROVIDED = "user_provided"  # User entered this directly
    INFERRED = "inferred"  # System inferred from other evidence
    GENERATED = "generated"  # AI-generated, needs review
    UNSUPPORTED = "unsupported"  # No evidence backing this claim


# Map string values to enum for database storage
TRUTH_LEVEL_MAP = {level.value: level for level in TruthLevel}
