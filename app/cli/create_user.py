"""Create a user from the command line."""

import argparse
import asyncio
import logging
import sys
from getpass import getpass

from app.adapters.orm import bind_mappers
from app.container import Container
from app.domain.commands import CreateUserCommand
from app.domain.exceptions import ConflictError, ValidationError
from app.settings import Settings


async def _create(email: str, username: str, password: str) -> None:
    # The bus logs a failed command with its traceback, which is what a server
    # wants and noise in front of someone at a prompt: this command reports its
    # own failures. Anything it does not catch still prints its traceback.
    logging.getLogger("app.service_layer").setLevel(logging.CRITICAL)

    settings = Settings()
    container = Container()
    container.config.from_dict(settings.model_dump())
    bind_mappers()

    user_id = await container.command_bus().execute(
        CreateUserCommand(email=email, username=username, password=password)
    )

    print(f"Created user {username} <{email}> with id {user_id}")

    engine = container.db_engine()
    await engine.dispose()


def main() -> None:
    """Parse arguments and create the user."""
    parser = argparse.ArgumentParser(description="Create a user")
    parser.add_argument("--email", required=True)
    parser.add_argument("--username", required=True)
    parser.add_argument("--password", help="Prompt is used when omitted")
    args = parser.parse_args()

    password = args.password or getpass("Password: ")

    try:
        asyncio.run(_create(args.email, args.username, password))
    # ValidationError too: bcrypt refuses passwords over 72 bytes, and a
    # traceback is no way to tell that to someone at a prompt.
    except (ConflictError, ValidationError) as error:
        print(f"Error: {error}", file=sys.stderr)
        raise SystemExit(1) from error


if __name__ == "__main__":
    main()
