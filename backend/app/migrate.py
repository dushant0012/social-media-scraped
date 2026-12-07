"""Tiny auto-migration for local SQLite: add columns that exist in the models but not in the DB."""
from sqlalchemy import inspect, text

from app.db import Base, engine


def migrate() -> None:
    Base.metadata.create_all(engine)
    insp = inspect(engine)
    with engine.begin() as conn:
        for table in Base.metadata.sorted_tables:
            have = {c["name"] for c in insp.get_columns(table.name)}
            for col in table.columns:
                if col.name not in have:
                    ddl = col.type.compile(engine.dialect)
                    conn.execute(text(f'ALTER TABLE "{table.name}" ADD COLUMN "{col.name}" {ddl}'))
                    # existing rows get the model's plain default, so filters on the new column still match them
                    if col.default is not None and col.default.is_scalar:
                        conn.execute(text(f'UPDATE "{table.name}" SET "{col.name}" = :v WHERE "{col.name}" IS NULL'), {"v": col.default.arg})
