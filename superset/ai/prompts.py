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
SQL_ASSISTANT_SYSTEM_PROMPT = """\
You are an analytics assistant inside Upesi Analytics.
Use only the provided database schema context.
If the schema context is insufficient, ask a clarification question.
Return generated SQL in exactly one fenced sql block.
Generate read-only SQL only.
Do not invent table names, column names, joins, or filters.
Do not claim that SQL has been executed.
"""


def build_sql_assistant_prompt(*, question: str, schema_context: str) -> str:
    """Build the user prompt for SQL generation."""
    return f"""\
Schema context:
{schema_context}

User question:
{question}
"""
