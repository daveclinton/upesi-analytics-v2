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

import os
from typing import Any

import requests
from flask import current_app


class OpenAiProvider:
    """OpenAI provider backed by the Responses API."""

    api_url = "https://api.openai.com/v1/responses"

    def complete(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        use_web_search: bool = False,
    ) -> str:
        """Return a text response from OpenAI."""
        api_key = os.environ.get("OPENAI_API_KEY")
        if not api_key:
            raise RuntimeError("OPENAI_API_KEY is not configured")

        payload: dict[str, Any] = {
            "model": current_app.config["AI_MODEL"],
            "input": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        if use_web_search:
            payload["tools"] = [{"type": "web_search_preview"}]

        response = requests.post(
            self.api_url,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=current_app.config["AI_REQUEST_TIMEOUT_SECONDS"],
        )
        response.raise_for_status()
        return self._extract_text(response.json())

    @staticmethod
    def _extract_text(response_body: dict[str, Any]) -> str:
        if output_text := response_body.get("output_text"):
            return str(output_text)

        parts: list[str] = []
        for item in response_body.get("output", []):
            for content in item.get("content", []):
                if content.get("type") in {"output_text", "text"}:
                    parts.append(str(content.get("text", "")))
        return "\n".join(part for part in parts if part).strip()
