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

import re

import sqlglot
from sqlglot import exp

DISALLOWED_KEYWORDS = {
    "ALTER",
    "CREATE",
    "DELETE",
    "DROP",
    "GRANT",
    "INSERT",
    "MERGE",
    "REPLACE",
    "REVOKE",
    "TRUNCATE",
    "UPDATE",
}
SUSPICIOUS_COMMENT_RE = re.compile(
    r"(--|/\*).*(ignore\s+(all\s+)?(previous|prior)|system\s+prompt|"
    r"developer\s+instruction|prompt\s+injection)",
    re.IGNORECASE | re.DOTALL,
)
FIRST_KEYWORD_RE = re.compile(r"^\s*(?:/\*.*?\*/\s*)*(\w+)", re.DOTALL)


def validate_read_only_sql(sql: str) -> tuple[bool, str | None]:
    """Validate that SQL is a single read-only SELECT/WITH statement."""
    statement = sql.strip()
    if not statement:
        return False, "SQL is required."

    if SUSPICIOUS_COMMENT_RE.search(statement):
        return False, "SQL contains suspicious prompt-injection comments."

    match = FIRST_KEYWORD_RE.search(statement)
    first_keyword = match.group(1).upper() if match else ""
    if first_keyword not in {"SELECT", "WITH"}:
        return False, "Only read-only SELECT queries are allowed."

    keyword_pattern = r"\b(" + "|".join(sorted(DISALLOWED_KEYWORDS)) + r")\b"
    if re.search(keyword_pattern, statement, re.IGNORECASE):
        return False, "Only read-only SELECT queries are allowed."

    try:
        parsed = [expression for expression in sqlglot.parse(statement) if expression]
    except sqlglot.errors.SqlglotError:
        return False, "SQL could not be parsed."

    if len(parsed) != 1:
        return False, "Only one SQL statement is allowed."

    expression = parsed[0]
    if not isinstance(expression, (exp.Select, exp.Union, exp.Intersect, exp.Except)):
        return False, "Only read-only SELECT queries are allowed."

    return True, None
