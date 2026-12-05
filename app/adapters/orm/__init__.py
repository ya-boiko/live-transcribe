"""ORM layer."""

from app.adapters.orm.unit_of_work import SqlAlchemyUnitOfWork

__all__ = [
    "SqlAlchemyUnitOfWork",
    "bind_mappers",
]

_mappers_bound = False


def bind_mappers() -> None:
    """Define every module's tables and bind the imperative mappers.

    Idempotent, and it has to be: create_app, background processes, alembic
    and test fixtures all call it, and mapping an entity twice is an error.
    """
    global _mappers_bound

    if _mappers_bound:
        return

    from app.adapters.orm.tables import mapper_registry, metadata, users_table
    from app.domain.models import User
    from app.modules import define_all_tables

    define_all_tables(metadata)
    mapper_registry.map_imperatively(User, users_table)

    _mappers_bound = True
