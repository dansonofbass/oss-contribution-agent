"""Vercel ASGI entrypoint; never loads the owner's local .env in a cloud function."""

import os

from oss_agent.api import create_app
from oss_agent.config import Settings

app = create_app(Settings(_env_file=None, fieldwork_mode=os.getenv("FIELDWORK_MODE", "hosted")))
