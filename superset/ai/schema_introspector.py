# Licensed to the Apache Software Foundation (ASF) under one
# or more contributor license agreements.  See the NOTICE file
# distributed with this work for additional information
# regarding copyright ownership.  The ASF licenses this file
# to you under the Apache License, Version 2.0 (the
# "License"); you may not use this file except in compliance
# with the License.  You may obtain a copy of the License at
#
#   http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing,
# software distributed under the License is distributed on an
# "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY
# KIND, either express or implied.  See the License for the
# specific language governing permissions and limitations
# under the License.
from __future__ import annotations

from typing import Any, TypedDict

import sqlalchemy as sa
from flask import current_app

from superset.commands.database.exceptions import DatabaseNotFoundError
from superset.daos.database import DatabaseDAO
from superset.exceptions import SupersetSecurityException
from superset.extensions import security_manager
from superset.models.core import Database
from superset.sql.parse import Table


class ColumnMetadata(TypedDict):
    name: str
    type: str


class TableMetadata(TypedDict):
    name: str
    columns: list[ColumnMetadata]


class SchemaMetadata(TypedDict):
    database_id: int
    schema: str | None
    tables: list[TableMetadata]


def get_schema_metadata(database_id: int, schema: str | None) -> SchemaMetadata:
    """Return table and column metadata visible to the current user."""
    database = DatabaseDAO.find_by_id(database_id)
    if database is None:
        raise DatabaseNotFoundError()

    max_tables = current_app.config["AI_MAX_SCHEMA_TABLES"]
    max_columns = current_app.config["AI_MAX_COLUMNS_PER_TABLE"]
    tables: list[TableMetadata] = []

    with database.get_sqla_engine(schema=schema) as engine:
        inspector = sa.inspect(engine)
        table_names = inspector.get_table_names(schema=schema)

        for table_name in table_names:
            if len(tables) >= max_tables:
                break
            if not _can_access_table(database, table_name, schema):
                continue
            columns = [
                {
                    "name": column["name"],
                    "type": _stringify_column_type(column.get("type")),
                }
                for column in inspector.get_columns(table_name, schema=schema)[
                    :max_columns
                ]
            ]
            tables.append({"name": table_name, "columns": columns})

    return {"database_id": database_id, "schema": schema, "tables": tables}


def schema_metadata_to_prompt(metadata: SchemaMetadata) -> str:
    """Return compact schema text for model prompts."""
    lines = [
        f"Database id: {metadata['database_id']}",
        f"Schema: {metadata['schema'] or '(default)'}",
        "Tables:",
    ]
    for table in metadata["tables"]:
        columns = ", ".join(
            f"{column['name']} {column['type']}" for column in table["columns"]
        )
        lines.append(f"- {table['name']}: {columns}")
    return "\n".join(lines)


def _can_access_table(database: Database, table_name: str, schema: str | None) -> bool:
    if security_manager.can_access_database(database):
        return True
    try:
        security_manager.raise_for_access(
            database=database,
            table=Table(table_name, schema),
        )
    except SupersetSecurityException:
        return False
    return True


def _stringify_column_type(column_type: Any) -> str:
    return str(column_type) if column_type is not None else "UNKNOWN"
