"""View annotations must stay resolvable.

A method named after a builtin shadows it inside its own annotation, and
PEP 649 defers evaluation until something asks — so the failure surfaces
late and takes ``container.wire()`` with it.
"""

import inspect

from app.adapters.views import UserView


def test_every_user_view_annotation_resolves() -> None:
    for name, member in inspect.getmembers(UserView, inspect.isfunction):
        if name.startswith("_"):
            continue
        inspect.get_annotations(member, eval_str=True)
