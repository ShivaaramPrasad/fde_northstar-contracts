"""Regenerates Database/createTableStructure.sql and the OpenAPI JSON from the code.

Run from BackEnd:  .venv\\Scripts\\python tools_export.py
"""
import json
from pathlib import Path

from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateIndex, CreateTable

import app.models  # noqa: F401  (registers the tables)
from app.db import Base
from app.main import app

ROOT = Path(__file__).resolve().parent.parent

lines = [
    "-- Northstar CLM: PostgreSQL table structure, generated from BackEnd/app/models.py (python tools_export.py).",
    "-- The API also creates these tables on first start, so running this script is optional.",
    "-- Demo data (roles, users, suppliers, contracts) is loaded by BackEnd/app/seed.py on first start.",
    "",
]
dialect = postgresql.dialect()
for table in Base.metadata.sorted_tables:
    lines.append(str(CreateTable(table).compile(dialect=dialect)).strip() + ";")
    lines.extend(str(CreateIndex(ix).compile(dialect=dialect)).strip() + ";" for ix in sorted(table.indexes, key=lambda i: i.name))
    lines.append("")
(ROOT / "Database" / "createTableStructure.sql").write_text("\n".join(lines), encoding="utf-8", newline="\n")
(ROOT / "northstar-contracts-openapi.json").write_text(json.dumps(app.openapi(), indent=2), encoding="utf-8", newline="\n")
print(len(Base.metadata.tables), "tables exported")
