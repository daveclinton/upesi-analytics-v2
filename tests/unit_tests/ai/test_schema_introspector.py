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
from unittest.mock import MagicMock

import sqlalchemy as sa
from sqlalchemy.types import DateTime, Integer, String

from superset.ai.schema_introspector import (
    _is_date_or_time_type,
    _is_metric_candidate,
    _stringify_column_type,
    get_rich_table_metadata,
    schema_metadata_to_prompt,
)
from superset.ai.schema_relationships import (
    build_join_paths,
    get_table_relationships,
)


def test_stringify_column_type_with_type() -> None:
    result = _stringify_column_type(Integer())
    assert result == "INTEGER"


def test_stringify_column_type_none() -> None:
    result = _stringify_column_type(None)
    assert result == "UNKNOWN"


def test_is_date_or_time_type_with_datetime() -> None:
    assert _is_date_or_time_type(DateTime())


def test_is_date_or_time_type_with_string() -> None:
    assert not _is_date_or_time_type(String())


def test_is_date_or_time_type_none() -> None:
    assert not _is_date_or_time_type(None)


def test_is_metric_candidate_numeric_metric_name() -> None:
    assert _is_metric_candidate(Integer(), "total_revenue")


def test_is_metric_candidate_numeric_non_metric_name() -> None:
    assert not _is_metric_candidate(Integer(), "id")


def test_is_metric_candidate_non_numeric() -> None:
    assert not _is_metric_candidate(String(), "total_revenue")


def test_schema_metadata_to_prompt() -> None:
    metadata = {
        "database_id": 1,
        "schema": "public",
        "tables": [
            {
                "name": "sales",
                "columns": [
                    {"name": "id", "type": "INTEGER", "is_nullable": False},
                    {"name": "amount", "type": "DECIMAL", "is_nullable": True},
                ],
                "row_count_estimate": None,
                "primary_keys": ["id"],
            }
        ],
    }
    result = schema_metadata_to_prompt(metadata)
    assert "Database id: 1" in result
    assert "Schema: public" in result
    assert "sales" in result
    assert "id INTEGER" in result


def test_schema_metadata_to_prompt_default_schema() -> None:
    metadata = {
        "database_id": 1,
        "schema": None,
        "tables": [],
    }
    result = schema_metadata_to_prompt(metadata)
    assert "Schema: (default)" in result


def test_get_table_relationships_extracts_pk() -> None:
    mock_inspector = MagicMock()
    mock_inspector.get_pk_constraint.return_value = {
        "constrained_columns": ["id"],
        "name": "pk_users",
    }
    mock_inspector.get_foreign_keys.return_value = []

    result = get_table_relationships(mock_inspector, "users", "public")

    assert result["table_name"] == "users"
    assert result["primary_keys"] == ["id"]
    assert result["foreign_keys"] == []


def test_get_table_relationships_extracts_fk() -> None:
    mock_inspector = MagicMock()
    mock_inspector.get_pk_constraint.return_value = {"constrained_columns": ["id"]}
    mock_inspector.get_foreign_keys.return_value = [
        {
            "constrained_columns": ["user_id"],
            "referred_table": "users",
            "referred_columns": ["id"],
        }
    ]

    result = get_table_relationships(mock_inspector, "orders", "public")

    assert len(result["foreign_keys"]) == 1
    assert result["foreign_keys"][0]["column"] == "user_id"
    assert result["foreign_keys"][0]["referenced_table"] == "users"


def test_build_join_paths_from_fk() -> None:
    tables = [
        {
            "table_name": "users",
            "primary_keys": ["id"],
            "foreign_keys": [],
        },
        {
            "table_name": "orders",
            "primary_keys": ["id"],
            "foreign_keys": [
                {
                    "column": "user_id",
                    "referenced_table": "users",
                    "referenced_column": "id",
                }
            ],
        },
    ]

    join_paths = build_join_paths(tables)

    assert len(join_paths) == 1
    assert join_paths[0]["from_table"] == "orders"
    assert join_paths[0]["to_table"] == "users"
    assert join_paths[0]["confidence"] == "high"


def test_get_rich_table_metadata_structure() -> None:
    """Test that rich table metadata has expected structure."""
    mock_inspector = MagicMock()
    mock_inspector.get_columns.return_value = [
        {"name": "id", "type": Integer(), "nullable": False},
        {"name": "created_at", "type": DateTime(), "nullable": False},
        {"name": "amount", "type": sa.Numeric(), "nullable": True},
    ]
    mock_inspector.get_pk_constraint.return_value = {"constrained_columns": ["id"]}
    mock_inspector.get_foreign_keys.return_value = []

    result = get_rich_table_metadata(
        mock_inspector,
        "sales",
        "public",
        max_columns=50,
    )

    assert result["name"] == "sales"
    assert len(result["columns"]) == 3
    assert result["primary_keys"] == ["id"]
    assert result["row_count_estimate"] is None

    # Check column metadata
    id_col = next(c for c in result["columns"] if c["name"] == "id")
    assert id_col["is_primary_key"]
    assert not id_col["is_date_or_time"]

    created_col = next(c for c in result["columns"] if c["name"] == "created_at")
    assert created_col["is_date_or_time"]

    amount_col = next(c for c in result["columns"] if c["name"] == "amount")
    assert amount_col["is_metric_candidate"]
