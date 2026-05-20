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
"""Schema relationship detection for AI assistant."""

from __future__ import annotations

import logging
from typing import TypedDict

import sqlalchemy as sa
from sqlalchemy.engine import Engine
from sqlalchemy.engine.reflection import Inspector

logger = logging.getLogger(__name__)


class ForeignKeyConstraint(TypedDict):
    """Foreign key relationship."""

    column: str
    referenced_table: str
    referenced_column: str


class TableRelationships(TypedDict):
    """Relationships for a single table."""

    table_name: str
    primary_keys: list[str]
    foreign_keys: list[ForeignKeyConstraint]


class JoinPath(TypedDict):
    """Suggested join path between tables."""

    from_table: str
    to_table: str
    join_type: str  # "inner", "left", etc.
    conditions: list[dict[str, str]]  # [{"left": "col1", "right": "col2"}]
    confidence: str  # "high", "medium", "low"


class SchemaRelationships(TypedDict):
    """Complete relationship map for a schema."""

    database_id: int
    schema: str | None
    tables: list[TableRelationships]
    suggested_joins: list[JoinPath]


def get_table_relationships(
    inspector: Inspector, table_name: str, schema: str | None
) -> TableRelationships:
    """Extract PK and FK information for a table."""
    try:
        pk_info = inspector.get_pk_constraint(table_name, schema=schema)
        primary_keys = pk_info.get("constrained_columns", []) if pk_info else []
    except Exception:  # pylint: disable=broad-except
        logger.debug("Failed to inspect primary keys for %s", table_name, exc_info=True)
        primary_keys = []

    foreign_keys: list[ForeignKeyConstraint] = []
    try:
        fks = inspector.get_foreign_keys(table_name, schema=schema)
        for fk in fks:
            constrained_columns = fk.get("constrained_columns", [])
            referred_table = fk.get("referred_table")
            referred_columns = fk.get("referred_columns", [])

            if referred_table and constrained_columns and referred_columns:
                for i, col in enumerate(constrained_columns):
                    if i < len(referred_columns):
                        foreign_keys.append(
                            {
                                "column": col,
                                "referenced_table": referred_table,
                                "referenced_column": referred_columns[i],
                            }
                        )
    except Exception:  # pylint: disable=broad-except
        logger.debug("Failed to inspect foreign keys for %s", table_name, exc_info=True)

    return {
        "table_name": table_name,
        "primary_keys": primary_keys,
        "foreign_keys": foreign_keys,
    }


def build_join_paths(tables: list[TableRelationships]) -> list[JoinPath]:
    """Build suggested join paths from foreign key relationships."""
    join_paths: list[JoinPath] = []

    table_map = {t["table_name"]: t for t in tables}

    for table in tables:
        for fk in table["foreign_keys"]:
            referenced_table = fk["referenced_table"]
            if referenced_table in table_map:
                join_paths.append(
                    {
                        "from_table": table["table_name"],
                        "to_table": referenced_table,
                        "join_type": "left",
                        "conditions": [
                            {
                                "left": fk["column"],
                                "right": fk["referenced_column"],
                            }
                        ],
                        "confidence": "high",
                    }
                )

    return join_paths


def get_schema_relationships(
    database_id: int, schema: str | None, engine: Engine
) -> SchemaRelationships:
    """Build complete relationship map for a schema."""
    inspector = sa.inspect(engine)

    try:
        table_names = inspector.get_table_names(schema=schema)
    except Exception:  # pylint: disable=broad-except
        logger.debug("Failed to inspect schema table names", exc_info=True)
        table_names = []

    tables: list[TableRelationships] = []
    for table_name in table_names[:50]:
        try:
            table_rel = get_table_relationships(inspector, table_name, schema)
            tables.append(table_rel)
        except Exception:  # pylint: disable=broad-except
            logger.debug(
                "Failed to inspect relationships for %s",
                table_name,
                exc_info=True,
            )
            continue

    join_paths = build_join_paths(tables)

    return {
        "database_id": database_id,
        "schema": schema,
        "tables": tables,
        "suggested_joins": join_paths,
    }
