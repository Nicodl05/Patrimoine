"""Alembic environment. The connection is provided by foyer.db.migrate."""

from alembic import context

from foyer.db.models import Base

context.configure(
    connection=context.config.attributes["connection"],
    target_metadata=Base.metadata,
    render_as_batch=True,
)
with context.begin_transaction():
    context.run_migrations()
