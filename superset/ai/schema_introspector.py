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

import logging
from typing import Any, cast, TypedDict

import sqlalchemy as sa
from flask import current_app
from sqlalchemy.engine.reflection import Inspector

from superset.ai.schema_cache import (
    get_cached_schema_summary,
    set_cached_schema_summary,
)
from superset.ai.schema_relationships import get_schema_relationships
from superset.commands.database.exceptions import DatabaseNotFoundError
from superset.daos.database import DatabaseDAO
from superset.exceptions import SupersetSecurityException
from superset.extensions import security_manager
from superset.models.core import Database
from superset.sql.parse import Table

logger = logging.getLogger(__name__)


class ColumnMetadata(TypedDict):
    name: str
    type: str
    is_nullable: bool


class RichColumnMetadata(TypedDict):
    """Extended column metadata with analytical hints."""

    name: str
    type: str
    is_nullable: bool
    is_primary_key: bool
    is_foreign_key: bool
    is_date_or_time: bool
    is_metric_candidate: bool
    cardinality_estimate: str | None  # "low", "medium", "high", None


class TableMetadata(TypedDict):
    name: str
    columns: list[ColumnMetadata]
    row_count_estimate: int | None
    primary_keys: list[str]


class RichTableMetadata(TypedDict):
    """Extended table metadata with relationships."""

    name: str
    columns: list[RichColumnMetadata]
    row_count_estimate: int | None
    primary_keys: list[str]
    foreign_keys: list[dict[str, str]]


class SchemaMetadata(TypedDict):
    database_id: int
    schema: str | None
    tables: list[TableMetadata]


class SchemaSummary(TypedDict):
    """Rich schema summary for AI assistant."""

    database_id: int
    schema: str | None
    tables: list[RichTableMetadata]
    relationships: list[dict[str, Any]]
    suggested_metrics: list[dict[str, str]]
    suggested_time_columns: list[dict[str, str]]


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
                    "is_nullable": column.get("nullable", True),
                }
                for column in inspector.get_columns(table_name, schema=schema)[
                    :max_columns
                ]
            ]
            tables.append(
                {
                    "name": table_name,
                    "columns": columns,
                    "row_count_estimate": None,
                    "primary_keys": _get_primary_keys(inspector, table_name, schema),
                }
            )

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


def _is_date_or_time_type(column_type: Any) -> bool:
    """Check if column type is date or time related."""
    if column_type is None:
        return False
    type_name = str(column_type).lower()
    date_keywords = ["date", "time", "timestamp", "datetime", "year", "month", "day"]
    return any(keyword in type_name for keyword in date_keywords)


def _is_metric_candidate(column_type: Any, column_name: str) -> bool:
    """Check if column could be a metric (numeric, likely to be aggregated)."""
    if column_type is None:
        return False
    type_name = str(column_type).lower()

    # Numeric types
    numeric_types = [
        "int",
        "float",
        "decimal",
        "numeric",
        "double",
        "real",
        "money",
        "amount",
    ]
    is_numeric = any(t in type_name for t in numeric_types)

    # Common metric naming patterns
    metric_patterns = [
        "amount",
        "price",
        "cost",
        "revenue",
        "sales",
        "quantity",
        "count",
        "total",
        "sum",
        "avg",
        "value",
        "score",
        "rating",
    ]
    has_metric_name = any(pattern in column_name.lower() for pattern in metric_patterns)

    return is_numeric and has_metric_name


def _get_primary_keys(
    inspector: Inspector, table_name: str, schema: str | None
) -> list[str]:
    """Get primary key columns for a table."""
    try:
        pk = inspector.get_pk_constraint(table_name, schema=schema)
        return pk.get("constrained_columns", []) if pk else []
    except Exception:  # pylint: disable=broad-except
        logger.debug("Failed to inspect primary keys for %s", table_name, exc_info=True)
        return []


def _get_foreign_keys(
    inspector: Inspector, table_name: str, schema: str | None
) -> list[dict[str, str]]:
    """Get foreign key relationships for a table."""
    fks: list[dict[str, str]] = []
    try:
        foreign_keys = inspector.get_foreign_keys(table_name, schema=schema)
        for fk in foreign_keys:
            constrained_cols = fk.get("constrained_columns", [])
            referred_table = fk.get("referred_table")
            referred_cols = fk.get("referred_columns", [])
            if referred_table and constrained_cols:
                fks.append(
                    {
                        "column": constrained_cols[0],
                        "referenced_table": referred_table,
                        "referenced_column": referred_cols[0] if referred_cols else "",
                    }
                )
    except Exception:  # pylint: disable=broad-except
        logger.debug("Failed to inspect foreign keys for %s", table_name, exc_info=True)
    return fks


def get_rich_table_metadata(
    inspector: Inspector,
    table_name: str,
    schema: str | None,
    max_columns: int = 50,
) -> RichTableMetadata:
    """Get enriched metadata for a single table."""
    columns_info = inspector.get_columns(table_name, schema=schema)[:max_columns]

    primary_keys = _get_primary_keys(inspector, table_name, schema)
    foreign_keys = _get_foreign_keys(inspector, table_name, schema)
    fk_columns = {fk["column"] for fk in foreign_keys}

    columns: list[RichColumnMetadata] = []
    for col in columns_info:
        col_name = col["name"]
        col_type = col.get("type")

        columns.append(
            {
                "name": col_name,
                "type": _stringify_column_type(col_type),
                "is_nullable": col.get("nullable", True),
                "is_primary_key": col_name in primary_keys,
                "is_foreign_key": col_name in fk_columns,
                "is_date_or_time": _is_date_or_time_type(col_type),
                "is_metric_candidate": _is_metric_candidate(col_type, col_name),
                "cardinality_estimate": None,
            }
        )

    return {
        "name": table_name,
        "columns": columns,
        "row_count_estimate": None,
        "primary_keys": primary_keys,
        "foreign_keys": foreign_keys,
    }


def get_schema_summary(database_id: int, schema: str | None) -> SchemaSummary:
    """Get rich schema summary with relationships and suggestions."""
    cached = get_cached_schema_summary(database_id, schema)
    if cached:
        return cast(SchemaSummary, cached)

    database = DatabaseDAO.find_by_id(database_id)
    if database is None:
        raise DatabaseNotFoundError()

    max_tables = current_app.config.get("AI_MAX_SCHEMA_TABLES", 20)
    max_columns = current_app.config.get("AI_MAX_COLUMNS_PER_TABLE", 50)

    tables: list[RichTableMetadata] = []
    suggested_metrics: list[dict[str, str]] = []
    suggested_time_columns: list[dict[str, str]] = []

    with database.get_sqla_engine(schema=schema) as engine:
        inspector = sa.inspect(engine)
        try:
            table_names = inspector.get_table_names(schema=schema)
        except Exception:  # pylint: disable=broad-except
            logger.debug("Failed to inspect schema table names", exc_info=True)
            table_names = []

        for table_name in table_names:
            if len(tables) >= max_tables:
                break
            if not _can_access_table(database, table_name, schema):
                continue

            try:
                table_meta = get_rich_table_metadata(
                    inspector,
                    table_name,
                    schema,
                    max_columns,
                )
                tables.append(table_meta)
                _collect_column_suggestions(
                    table_meta,
                    suggested_metrics,
                    suggested_time_columns,
                )
            except Exception:  # pylint: disable=broad-except
                logger.debug(
                    "Failed to build rich metadata for %s",
                    table_name,
                    exc_info=True,
                )
                continue

    try:
        with database.get_sqla_engine(schema=schema) as engine:
            relationships = get_schema_relationships(database_id, schema, engine)
    except Exception:  # pylint: disable=broad-except
        logger.debug("Failed to inspect schema relationships", exc_info=True)
        relationships = {
            "database_id": database_id,
            "schema": schema,
            "tables": [],
            "suggested_joins": [],
        }

    result: SchemaSummary = {
        "database_id": database_id,
        "schema": schema,
        "tables": tables,
        "relationships": relationships["suggested_joins"],
        "suggested_metrics": suggested_metrics[:20],
        "suggested_time_columns": suggested_time_columns[:20],
    }

    set_cached_schema_summary(database_id, schema, result)

    return result


def _collect_column_suggestions(
    table_meta: RichTableMetadata,
    suggested_metrics: list[dict[str, str]],
    suggested_time_columns: list[dict[str, str]],
) -> None:
    for col in table_meta["columns"]:
        if col["is_metric_candidate"]:
            suggested_metrics.append(
                {
                    "table": table_meta["name"],
                    "column": col["name"],
                    "type": col["type"],
                }
            )
        if col["is_date_or_time"]:
            suggested_time_columns.append(
                {
                    "table": table_meta["name"],
                    "column": col["name"],
                    "type": col["type"],
                }
            )
