"""Base classes for domain entities."""

from dataclasses import dataclass


@dataclass
class Entity:
    """Base class for domain entities.

    Deliberately empty: domain event collection lives in the messaging
    module, which provides EventfulEntity(Entity).
    """
