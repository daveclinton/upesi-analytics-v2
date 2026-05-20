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
import re
from time import time
from typing import Any
from uuid import uuid4

from flask import current_app, jsonify, request
from flask_appbuilder.api import expose, permission_name, protect, rison, safe
from marshmallow import ValidationError

from superset.ai.prompts import (
    build_sql_assistant_prompt,
    SQL_ASSISTANT_SYSTEM_PROMPT,
)
from superset.ai.providers import get_ai_provider
from superset.ai.schema_introspector import (
    get_schema_metadata,
    get_schema_summary,
    schema_metadata_to_prompt,
)
from superset.ai.schemas import (
    ai_schema_query_schema,
    AiChatCompletionsSchema,
    AiChatSchema,
    AiValidateSqlSchema,
)
from superset.ai.sql_guardrails import validate_read_only_sql
from superset.extensions import event_logger
from superset.views.base_api import (
    BaseSupersetApi,
    requires_json,
    statsd_metrics,
    validate_feature_flags,
)

logger = logging.getLogger(__name__)

SQL_BLOCK_RE = re.compile(r"```sql\s*(.*?)```", re.IGNORECASE | re.DOTALL)


class AiRestApi(BaseSupersetApi):
    """REST API for the Upesi AI assistant."""

    allow_browser_login = True
    class_permission_name = "SQLLab"
    resource_name = "ai"
    openapi_spec_tag = "AI"
    apispec_parameter_schemas = {
        "ai_schema_query_schema": ai_schema_query_schema,
    }

    @expose("/schema", methods=("GET",))
    @protect()
    @safe
    @statsd_metrics
    @permission_name("read")
    @validate_feature_flags(["UPESI_AI_ASSISTANT"])
    @event_logger.log_this_with_context(
        action=lambda self, *args, **kwargs: f"{self.__class__.__name__}.schema",
        log_to_statsd=False,
    )
    @rison(ai_schema_query_schema)
    def schema(self, **kwargs: Any) -> Any:
        """Return database schema metadata for AI prompts."""
        args = kwargs["rison"]
        metadata = get_schema_metadata(args["database_id"], args.get("schema"))
        return self.response(200, result=metadata)

    @expose("/schema/summary", methods=("GET",))
    @protect()
    @safe
    @statsd_metrics
    @permission_name("read")
    @validate_feature_flags(["UPESI_AI_ASSISTANT"])
    @event_logger.log_this_with_context(
        action=lambda self, *args, **kwargs: (
            f"{self.__class__.__name__}.schema_summary"
        ),
        log_to_statsd=False,
    )
    @rison(ai_schema_query_schema)
    def schema_summary_endpoint(self, **kwargs: Any) -> Any:
        """Return rich schema summary with relationships and suggestions."""
        args = kwargs["rison"]
        try:
            summary = get_schema_summary(args["database_id"], args.get("schema"))
            return self.response(200, result=summary)
        except Exception as ex:
            logger.exception("Failed to generate schema summary")
            return self.response(500, message=str(ex))

    @expose("/validate-sql", methods=("POST",))
    @protect()
    @safe
    @statsd_metrics
    @permission_name("read")
    @validate_feature_flags(["UPESI_AI_ASSISTANT"])
    @requires_json
    @event_logger.log_this_with_context(
        action=lambda self, *args, **kwargs: (
            f"{self.__class__.__name__}.validate_sql"
        ),
        log_to_statsd=False,
    )
    def validate_sql(self) -> Any:
        """Validate that a SQL string is read-only."""
        try:
            payload = AiValidateSqlSchema().load(request.json)
        except ValidationError as ex:
            return self.response(400, message=ex.normalized_messages())

        valid, reason = validate_read_only_sql(payload["sql"])
        return self.response(200, result={"valid": valid, "reason": reason})

    @expose("/chat", methods=("POST",))
    @protect()
    @safe
    @statsd_metrics
    @permission_name("read")
    @validate_feature_flags(["UPESI_AI_ASSISTANT"])
    @requires_json
    @event_logger.log_this_with_context(
        action=lambda self, *args, **kwargs: f"{self.__class__.__name__}.chat",
        log_to_statsd=False,
    )
    def chat(self) -> Any:
        """Generate an assistant response for a SQL Lab question."""
        try:
            payload = AiChatSchema().load(request.json)
        except ValidationError as ex:
            return self.response(400, message=ex.normalized_messages())

        metadata = get_schema_metadata(payload["database_id"], payload.get("schema"))
        user_prompt = build_sql_assistant_prompt(
            question=payload["question"],
            schema_context=schema_metadata_to_prompt(metadata),
        )

        try:
            answer = get_ai_provider().complete(
                system_prompt=SQL_ASSISTANT_SYSTEM_PROMPT,
                user_prompt=user_prompt,
            )
        except Exception as ex:  # pylint: disable=broad-except
            logger.exception("AI chat request failed")
            return self.response(502, message=str(ex))

        warnings: list[str] = []
        sql = _extract_sql(answer)
        if sql:
            valid, reason = validate_read_only_sql(sql)
            if not valid:
                warnings.append(reason or "Generated SQL failed validation.")
                sql = None

        return self.response(
            200,
            result={"answer": answer, "sql": sql, "warnings": warnings},
        )

    @expose("/chat/completions", methods=("POST",))
    @protect()
    @safe
    @statsd_metrics
    @permission_name("read")
    @validate_feature_flags(["UPESI_AI_ASSISTANT"])
    @requires_json
    @event_logger.log_this_with_context(
        action=lambda self, *args, **kwargs: (
            f"{self.__class__.__name__}.chat_completions"
        ),
        log_to_statsd=False,
    )
    def chat_completions(self) -> Any:
        """Generate an OpenAI-compatible chat completion for Ant Design X."""
        try:
            payload = AiChatCompletionsSchema().load(request.json)
        except ValidationError as ex:
            return self.response(400, message=ex.normalized_messages())

        question = _latest_user_message(payload["messages"])
        if not question:
            return self.response(400, message="A user message is required.")

        metadata = get_schema_metadata(payload["database_id"], payload.get("schema"))
        user_prompt = build_sql_assistant_prompt(
            question=question,
            schema_context=schema_metadata_to_prompt(metadata),
        )

        try:
            answer = get_ai_provider().complete(
                system_prompt=SQL_ASSISTANT_SYSTEM_PROMPT,
                user_prompt=user_prompt,
            )
        except Exception as ex:  # pylint: disable=broad-except
            logger.exception("AI chat completion request failed")
            return self.response(502, message=str(ex))

        if sql := _extract_sql(answer):
            valid, reason = validate_read_only_sql(sql)
            if not valid:
                answer = (
                    f"{answer}\n\nWarning: "
                    f"{reason or 'Generated SQL failed validation.'}"
                )

        return jsonify(
            {
                "id": f"chatcmpl-{uuid4().hex}",
                "object": "chat.completion",
                "created": int(time()),
                "model": payload.get("model") or current_app.config["AI_MODEL"],
                "choices": [
                    {
                        "index": 0,
                        "message": {
                            "role": "assistant",
                            "content": answer,
                            "reasoning_content": None,
                            "refusal": None,
                            "annotations": [],
                        },
                        "logprobs": None,
                        "finish_reason": "stop",
                    },
                ],
                "service_tier": None,
                "system_fingerprint": None,
                "usage": {
                    "completion_tokens": 0,
                    "prompt_tokens": 0,
                    "total_tokens": 0,
                    "completion_tokens_details": {
                        "reasoning_tokens": 0,
                        "audio_tokens": 0,
                        "accepted_prediction_tokens": 0,
                        "rejected_prediction_tokens": 0,
                    },
                    "prompt_tokens_details": {
                        "cached_tokens": 0,
                        "audio_tokens": 0,
                    },
                },
            }
        )


def _extract_sql(answer: str) -> str | None:
    if match := SQL_BLOCK_RE.search(answer):
        return match.group(1).strip()
    return None


def _latest_user_message(messages: list[dict[str, Any]]) -> str | None:
    for message in reversed(messages):
        if message.get("role") == "user":
            return _message_content_to_text(message.get("content"))
    return None


def _message_content_to_text(content: Any) -> str | None:
    if isinstance(content, str):
        return content
    if isinstance(content, dict):
        text = content.get("text")
        return text if isinstance(text, str) else None
    if isinstance(content, list):
        parts = [
            item.get("text")
            for item in content
            if isinstance(item, dict) and isinstance(item.get("text"), str)
        ]
        return "\n".join(parts) if parts else None
    return None
