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
from marshmallow import fields, INCLUDE, Schema
from marshmallow.validate import Length, Range

ai_schema_query_schema = {
    "type": "object",
    "properties": {
        "database_id": {"type": "integer"},
        "schema": {"type": "string"},
    },
    "required": ["database_id"],
}


class AiChatSchema(Schema):
    """Request body for SQL assistant chat."""

    database_id = fields.Integer(required=True, validate=Range(min=1))
    schema = fields.String(allow_none=True)
    question = fields.String(required=True, validate=Length(min=1, max=4000))
    history = fields.List(fields.Dict(), load_default=list)


class AiChatCompletionsSchema(Schema):
    """OpenAI-compatible request body for SQL assistant chat."""

    database_id = fields.Integer(required=True, validate=Range(min=1))
    schema = fields.String(allow_none=True)
    messages = fields.List(fields.Dict(), required=True)
    model = fields.String(load_default=None, allow_none=True)
    stream = fields.Boolean(load_default=False)

    class Meta:
        unknown = INCLUDE


class AiValidateSqlSchema(Schema):
    """Request body for read-only SQL validation."""

    sql = fields.String(required=True, validate=Length(min=1, max=100000))
