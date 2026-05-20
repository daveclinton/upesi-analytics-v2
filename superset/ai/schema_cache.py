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
"""Caching utilities for AI schema introspection."""

from __future__ import annotations

import hashlib
import logging
from typing import Any

from flask import current_app

from superset.extensions import cache_manager

logger = logging.getLogger(__name__)


def _make_cache_key(database_id: int, schema: str | None, suffix: str = "") -> str:
    """Generate a cache key for schema metadata."""
    key_data = f"ai:schema:{database_id}:{schema or 'default'}:{suffix}"
    return hashlib.sha256(key_data.encode()).hexdigest()


def get_cached_schema_summary(
    database_id: int, schema: str | None
) -> dict[str, Any] | None:
    """Retrieve cached schema summary if available."""
    if not cache_manager or not cache_manager.cache:
        return None

    cache_key = _make_cache_key(database_id, schema, "summary")
    try:
        return cache_manager.cache.get(cache_key)
    except Exception:  # pylint: disable=broad-except
        logger.debug("Failed to read AI schema summary cache", exc_info=True)
        return None


def set_cached_schema_summary(
    database_id: int, schema: str | None, data: dict[str, Any]
) -> None:
    """Cache schema summary with configurable TTL."""
    if not cache_manager or not cache_manager.cache:
        return

    cache_key = _make_cache_key(database_id, schema, "summary")
    timeout = current_app.config.get("AI_SCHEMA_CACHE_TIMEOUT", 3600)  # 1 hour default

    try:
        cache_manager.cache.set(cache_key, data, timeout=timeout)
    except Exception:  # pylint: disable=broad-except
        logger.debug("Failed to write AI schema summary cache", exc_info=True)


def invalidate_schema_cache(database_id: int, schema: str | None = None) -> None:
    """Invalidate cached schema data for a database or specific schema."""
    if not cache_manager or not cache_manager.cache:
        return

    if schema is not None:
        # Invalidate specific schema
        cache_key = _make_cache_key(database_id, schema, "summary")
        try:
            cache_manager.cache.delete(cache_key)
        except Exception:  # pylint: disable=broad-except
            logger.debug("Failed to delete AI schema summary cache", exc_info=True)


def get_cached_relationships(
    database_id: int, schema: str | None
) -> dict[str, Any] | None:
    """Retrieve cached relationships if available."""
    if not cache_manager or not cache_manager.cache:
        return None

    cache_key = _make_cache_key(database_id, schema, "relationships")
    try:
        return cache_manager.cache.get(cache_key)
    except Exception:  # pylint: disable=broad-except
        logger.debug("Failed to read AI schema relationships cache", exc_info=True)
        return None


def set_cached_relationships(
    database_id: int, schema: str | None, data: dict[str, Any]
) -> None:
    """Cache relationships with configurable TTL."""
    if not cache_manager or not cache_manager.cache:
        return

    cache_key = _make_cache_key(database_id, schema, "relationships")
    timeout = current_app.config.get("AI_SCHEMA_CACHE_TIMEOUT", 3600)

    try:
        cache_manager.cache.set(cache_key, data, timeout=timeout)
    except Exception:  # pylint: disable=broad-except
        logger.debug("Failed to write AI schema relationships cache", exc_info=True)
