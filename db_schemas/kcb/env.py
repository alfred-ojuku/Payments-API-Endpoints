from sqlalchemy import create_engine
from logging.config import fileConfig
from alembic import context
from database.connection import Base
import os

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata

db_url = os.getenv("KCB_DATABASE_URL_PROD")

DATABASE_URL_SYNC = db_url.replace("mysql+aiomysql", "mysql+mysqlconnector")

engine = create_engine(DATABASE_URL_SYNC, future=True)

def do_migrations(connection):
    """Helper function to configure and run migrations."""
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()

def run_migrations_online() -> None:
    """Run migrations in 'online' mode with a synchronous engine."""
    with engine.connect() as connection:
        do_migrations(connection)

def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode."""
    url = config.get_main_option("sqlalchemy.url")
    context.configure(url=url, target_metadata=target_metadata, literal_binds=True, dialect_opts={"paramstyle": "named"})
    with context.begin_transaction():
        context.run_migrations()

if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()