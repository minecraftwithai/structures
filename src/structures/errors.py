"""Project exception hierarchy.

Every error raised on purpose derives from :class:`StructuresError`, so the adapters can show its
message. Messages must be actionable: say what is wrong and how to fix it.
"""


class StructuresError(Exception):
    """Base class for all structures errors."""


class SpecError(StructuresError):
    """The structure spec is invalid."""


class ResourceError(StructuresError):
    """The game or the resources of a mod cannot be found or read."""


class ConflictError(StructuresError):
    """Writing would destroy work that this tool did not make."""
