#!/bin/sh

. .venv/bin/activate

alembic upgrade head \
  && uvicorn --factory --host 0.0.0.0 app.main:create_app
