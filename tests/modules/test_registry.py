"""Module registry: table definition, gating and router collection."""

from types import SimpleNamespace

import pytest
from fastapi import APIRouter
from sqlalchemy import Column, Integer, MetaData, Table

from app.modules import define_all_tables, load_enabled


class _SpyContainer:
    """Stands in for the DI container, recording what gets wired."""

    def __init__(self) -> None:
        self.wired: list[list[str]] = []

    def wire(self, packages: list[str]) -> None:
        """Record the packages a registration asked to wire."""
        self.wired.append(packages)


def _module(name: str, *, with_table: bool = False, with_router: bool = False):
    """Build a stand-in module exposing the parts of the contract we need."""
    calls: list[str] = []

    def register(container) -> None:
        calls.append("register")

    module = SimpleNamespace(__name__=f"app.modules.{name}", calls=calls, register=register)

    if with_table:

        def define_tables(metadata: MetaData) -> None:
            calls.append("define_tables")
            Table(f"{name}_items", metadata, Column("id", Integer, primary_key=True))

        module.define_tables = define_tables

    if with_router:
        module.router = APIRouter(prefix=f"/api/{name}")

    return module


def test_tables_are_defined_even_for_disabled_modules():
    metadata = MetaData()
    alpha = _module("alpha", with_table=True)
    beta = _module("beta", with_table=True)

    define_all_tables(metadata, modules={"alpha": alpha, "beta": beta})

    assert set(metadata.tables) == {"alpha_items", "beta_items"}


def test_module_without_define_tables_is_skipped():
    metadata = MetaData()

    define_all_tables(metadata, modules={"alpha": _module("alpha")})

    assert not metadata.tables


def test_only_enabled_modules_are_registered():
    alpha = _module("alpha")
    beta = _module("beta")

    load_enabled(container=_SpyContainer(), names=["alpha"], modules={"alpha": alpha, "beta": beta})

    assert alpha.calls == ["register"]
    assert beta.calls == []


def test_routers_of_enabled_modules_are_returned_in_order():
    alpha = _module("alpha", with_router=True)
    beta = _module("beta", with_router=True)

    routers = load_enabled(
        container=_SpyContainer(), names=["beta", "alpha"], modules={"alpha": alpha, "beta": beta}
    )

    assert [r.prefix for r in routers] == ["/api/beta", "/api/alpha"]


def test_module_without_router_contributes_nothing():
    routers = load_enabled(
        container=_SpyContainer(), names=["alpha"], modules={"alpha": _module("alpha")}
    )

    assert routers == []


def test_unknown_module_name_fails_loudly():
    with pytest.raises(ValueError, match="nope"):
        load_enabled(container=_SpyContainer(), names=["nope"], modules={"alpha": _module("alpha")})


def test_an_enabled_module_package_gets_wired():
    container = _SpyContainer()

    load_enabled(container=container, names=["alpha"], modules={"alpha": _module("alpha")})

    assert container.wired == [["app.modules.alpha"]]


def test_a_disabled_module_package_is_not_wired():
    container = _SpyContainer()

    load_enabled(
        container=container,
        names=[],
        modules={"alpha": _module("alpha")},
    )

    assert container.wired == []


def test_a_real_container_accepts_module_registration():
    """The contract is exercised against the actual DI container, not a stub."""
    from app.container import Container
    from app.settings import Settings

    container = Container()
    container.config.from_dict(Settings().model_dump())
    registered: list[object] = []

    module = _module("alpha")
    # A real container really imports what it is told to wire, so the stand-in
    # has to name a package that exists. app.modules holds no submodules yet.
    module.__name__ = "app.modules"
    module.register = registered.append

    load_enabled(container=container, names=["alpha"], modules={"alpha": module})

    assert registered == [container]
