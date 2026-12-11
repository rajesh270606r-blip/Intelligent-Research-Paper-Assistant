"""Alembic reads the database address from the same settings as the app."""
from alembic import context

from app.config import get_settings
from app.database import models  # noqa: F401  (registers the tables)
from app.database.session import Base, Database

# The running app passes its own database address; the command line uses the settings.
url = context.config.attributes.get("database_url")
if url is None:
    settings = get_settings()
    settings.output_dir.mkdir(parents=True, exist_ok=True)
    url = settings.database_url
engine = Database(url).engine

with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata, render_as_batch=True)
    with context.begin_transaction():
        context.run_migrations()
engine.dispose()
