"""Registry of pluggable modules.

A module is a package under ``app.modules`` exposing any of three optional
attributes:

* ``register(container) -> None`` — wire providers into the DI container
* ``router: APIRouter`` — HTTP surface
* ``define_tables(metadata) -> None`` — table definitions

Which modules are active is decided by ``MODULES__ENABLED``; the core never
imports a module by name.

**Every module is imported, enabled or not** — table definitions must reach
``metadata`` regardless, or alembic autogenerate would emit a migration
dropping a disabled module's tables. A module must therefore import cleanly
without its optional third-party dependencies: keep those imports inside
``register()`` or inside the functions that need them, never at package
level. Only ``register()`` and the router are gated by ``MODULES__ENABLED``.
"""

from __future__ import annotations

import importlib
import pkgutil
from collections.abc import Iterable, Mapping
from types import ModuleType
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from fastapi import APIRouter
    from sqlalchemy import MetaData

__all__ = [
    "define_all_tables",
    "discover_modules",
    "load_enabled",
]


def discover_modules() -> dict[str, ModuleType]:
    """Import every package under app.modules, enabled or not."""
    import app.modules as package

    found: dict[str, ModuleType] = {}
    for info in pkgutil.iter_modules(package.__path__):
        if info.ispkg:
            found[info.name] = importlib.import_module(f"{package.__name__}.{info.name}")
    return found


def define_all_tables(metadata: MetaData, modules: Mapping[str, Any] | None = None) -> None:
    """Define the tables of every module, whether it is enabled or not.

    Alembic autogenerate compares metadata against the live database. If a
    disabled module's tables were absent from metadata, autogenerate would
    emit a migration dropping them. Declaring a Table costs nothing, so the
    tables are always defined and only behaviour is gated.
    """
    for module in (discover_modules() if modules is None else modules).values():
        define = getattr(module, "define_tables", None)
        if define is not None:
            define(metadata)


def load_enabled(
    container: Any,
    names: Iterable[str],
    modules: Mapping[str, Any] | None = None,
) -> list[APIRouter]:
    """Register the named modules and return their routers, in the given order.

    Each enabled module's own package is wired into the container right after
    it registers, so that a module router may use ``Provide[...]`` markers the
    way the core routers do.

    Raises:
        ValueError: if a name has no matching module — a typo in
            ``MODULES__ENABLED`` must fail at startup, not silently disable
            half the application.
    """
    available = discover_modules() if modules is None else modules
    routers: list[APIRouter] = []

    for name in names:
        module = available.get(name)
        if module is None:
            raise ValueError(f"Unknown module {name!r}. Available: {sorted(available) or 'none'}")
        register = getattr(module, "register", None)
        if register is not None:
            register(container)

        # Wire the module's own package: a module router written like the core
        # ones uses Provide[...] markers, and those stay inert until wired.
        container.wire(packages=[module.__name__])

        router = getattr(module, "router", None)
        if router is not None:
            routers.append(router)

    return routers
