# Upesi AI Workspace Implementation Plan

This plan is written for hand implementation inside the existing Superset codebase. The goal is to add AI features carefully without breaking Superset's existing database, permission, SQL Lab, Explore, and Dashboard flows.

## Goal

Build an AI workspace inside Upesi Analytics that can:

- Understand connected database schemas
- Generate SQL from natural language
- Explain tables and columns
- Suggest charts and dashboards from query results
- Run competitor and market research with AI web search

Start with SQL Lab because it already has database, schema, and query-editor context. Expand to Explore and Dashboard after the backend AI layer is stable.

## Guiding Rules

- Keep API routes under `/api/v1/ai/...`, not `/upesi/...`.
- Do not auto-run AI-generated SQL. Always require user confirmation.
- Treat AI output as untrusted text until validated.
- Only expose metadata the current user is allowed to access.
- Do not send raw table data to the model in v1.
- Start behind a feature flag.
- Prefer focused unit tests over broad end-to-end tests.

## Phase 1: Configuration And Feature Flag

Add AI config in `superset/config.py`:

```python
FEATURE_FLAGS = {
    # existing flags...
    "UPESI_AI_ASSISTANT": False,
}

AI_PROVIDER = "openai"
AI_MODEL = "claude-sonnet-4-5"
AI_ENABLE_WEB_RESEARCH = False
AI_ENABLE_SCHEMA_CACHE = True
AI_MAX_SCHEMA_TABLES = 50
AI_MAX_COLUMNS_PER_TABLE = 80
AI_SCHEMA_SAMPLE_VALUES_ENABLED = False
```

Enable locally in `superset_config.py`:

```python
FEATURE_FLAGS = {
    **FEATURE_FLAGS,
    "UPESI_AI_ASSISTANT": True,
}

AI_ENABLE_WEB_RESEARCH = True
```

Use environment variables for secrets:

```bash
ANTHROPIC_API_KEY=...
OPENAI_API_KEY=...
```

Do not commit real keys.

## Phase 2: Backend File Structure

Create these files:

```text
superset/ai/
  __init__.py
  api.py
  schemas.py
  providers/
    __init__.py
    base.py
    anthropic.py
    openai.py
  schema_introspector.py
  prompts.py
  sql_guardrails.py
  chart_suggester.py
  research.py
```

Recommended responsibilities:

- `api.py`: Superset REST API endpoints
- `schemas.py`: request/response validation schemas
- `providers/base.py`: common AI provider interface
- `providers/anthropic.py`: Anthropic implementation
- `providers/openai.py`: OpenAI implementation
- `schema_introspector.py`: reads allowed table/column metadata
- `prompts.py`: prompt templates
- `sql_guardrails.py`: validates AI-generated SQL before use
- `chart_suggester.py`: maps result metadata to chart ideas
- `research.py`: web research orchestration

## Phase 3: AI Provider Interface

In `superset/ai/providers/base.py`, define a small interface:

```python
from typing import Protocol


class AiProvider(Protocol):
    def complete(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        use_web_search: bool = False,
    ) -> str:
        ...
```

Then implement one provider first. Start with Anthropic or OpenAI, not both.

Keep provider selection in one place:

```python
def get_ai_provider() -> AiProvider:
    provider = current_app.config["AI_PROVIDER"]
    if provider == "anthropic":
        return AnthropicProvider()
    if provider == "openai":
        return OpenAiProvider()
    raise ValueError(f"Unsupported AI provider: {provider}")
```

## Phase 4: Schema Introspection

Create `superset/ai/schema_introspector.py`.

Input:

```python
database_id: int
schema: str | None
```

Output:

```python
{
    "database_id": 1,
    "schema": "public",
    "tables": [
        {
            "name": "orders",
            "columns": [
                {"name": "id", "type": "INTEGER"},
                {"name": "created_at", "type": "TIMESTAMP"},
                {"name": "revenue", "type": "NUMERIC"}
            ]
        }
    ]
}
```

Important implementation notes:

- Load `Database` using the Superset metadata DB.
- Check the current user can access the database.
- Use SQLAlchemy inspector for table and column metadata.
- Cap table count with `AI_MAX_SCHEMA_TABLES`.
- Cap columns per table with `AI_MAX_COLUMNS_PER_TABLE`.
- Do not include sample values in v1.
- Return structured JSON and a compact text version for prompts.

Possible helper functions:

```python
def get_schema_metadata(database_id: int, schema: str | None) -> dict:
    ...


def schema_metadata_to_prompt(metadata: dict) -> str:
    ...
```

## Phase 5: SQL Guardrails

Create `superset/ai/sql_guardrails.py`.

At minimum:

- Allow only one statement
- Allow only `SELECT` and `WITH`
- Block `DROP`, `DELETE`, `UPDATE`, `INSERT`, `ALTER`, `TRUNCATE`, `CREATE`, `GRANT`, `REVOKE`
- Reject empty SQL
- Reject SQL with suspicious prompt-injection comments if possible

Suggested function:

```python
def validate_read_only_sql(sql: str) -> tuple[bool, str | None]:
    ...
```

Return:

```python
(True, None)
```

or:

```python
(False, "Only read-only SELECT queries are allowed.")
```

## Phase 6: Backend API

Prefer Superset's API patterns rather than raw Flask blueprints.

Create endpoints:

```text
POST /api/v1/ai/chat
GET  /api/v1/ai/schema
GET  /api/v1/ai/schema/explain
POST /api/v1/ai/research
POST /api/v1/ai/chart-suggestions
POST /api/v1/ai/validate-sql
```

Start with only these three:

```text
POST /api/v1/ai/chat
GET  /api/v1/ai/schema
POST /api/v1/ai/validate-sql
```

`POST /api/v1/ai/chat` request:

```json
{
  "database_id": 1,
  "schema": "public",
  "question": "Show revenue by month",
  "history": []
}
```

Response:

```json
{
  "answer": "Here is a query...",
  "sql": "SELECT ...",
  "warnings": []
}
```

Register the API in the same place other APIs are registered, inside `superset/initialization/__init__.py`.

## Phase 7: Prompt Design

Create `superset/ai/prompts.py`.

SQL assistant system prompt should say:

- You are an analytics assistant inside Upesi Analytics.
- Use only the provided schema context.
- If the schema is insufficient, ask a clarification question.
- Return SQL in a single fenced `sql` block.
- Generate read-only SQL only.
- Do not invent table or column names.

Research prompt should say:

- Use web search only when research mode is enabled.
- Provide sources.
- Separate facts from assumptions.
- Do not mix private database context into public research unless explicitly requested.

Chart prompt should say:

- Return strict JSON.
- Suggest chart type, title, dimensions, metrics, and reason.
- Prefer simple chart choices first.

## Phase 8: Frontend File Structure

Start in SQL Lab:

```text
superset-frontend/src/SqlLab/components/AiAssistant/
  index.tsx
  ChatPanel.tsx
  MessageList.tsx
  MessageInput.tsx
  SqlSuggestion.tsx
  SchemaSummary.tsx
  types.ts
  hooks/
    useAiChat.ts
    useSqlLabContext.ts
```

Do not build a global sidebar first. Build the SQL Lab version, prove the workflow, then extract it later.

## Phase 9: SQL Lab Context Hook

Create `useSqlLabContext.ts`.

It should read:

- active database id
- active schema
- active query editor id
- current SQL

Use existing SQL Lab Redux state and actions. Avoid adding global state unless necessary.

The hook should return:

```ts
{
  databaseId?: number;
  schema?: string;
  queryEditorId?: string;
  currentSql?: string;
}
```

## Phase 10: AI Chat Hook

Create `useAiChat.ts`.

Responsibilities:

- Store local chat messages
- POST to `/api/v1/ai/chat`
- Track loading/error state
- Extract SQL blocks from responses
- Return messages and actions

Suggested state:

```ts
type AiMessage = {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  sql?: string;
};
```

## Phase 11: AI Panel UI

Use `@superset-ui/core/components` where possible.

The first UI can be simple:

- Header: `Upesi AI`
- Database/schema indicator
- Message list
- Input box
- Send button
- SQL suggestion card with:
  - Copy SQL
  - Insert into editor
  - Validate SQL

Do not auto-run SQL.

Mount in SQL Lab root layout:

```tsx
import AiAssistant from './components/AiAssistant';

// inside SQL Lab render
<>
  {existingSqlLabContent}
  {isFeatureEnabled(FeatureFlag.UpesiAiAssistant) && <AiAssistant />}
</>
```

You may need to add the feature flag enum on the frontend if it does not exist.

## Phase 12: Insert SQL Into Editor

Find the existing SQL Lab action for updating editor SQL.

Search:

```bash
rg "queryEditor.*Sql|setSql|sqlLab" superset-frontend/src/SqlLab
```

The button should dispatch the existing action rather than manipulating DOM or editor internals directly.

Expected flow:

1. User asks question
2. AI returns SQL
3. User clicks `Insert into editor`
4. SQL appears in active SQL Lab editor
5. User reviews and clicks Run manually

## Phase 13: Schema Explanation

After SQL generation works, add schema explanation.

Endpoint:

```text
GET /api/v1/ai/schema/explain?database_id=1&schema=public&table=orders
```

UI:

- Add a schema panel inside AI assistant
- Show tables
- Click table to ask AI for explanation

Cache explanations because they will be asked repeatedly.

## Phase 14: Research Mode

Add:

```text
POST /api/v1/ai/research
```

Request:

```json
{
  "query": "Who are the top competitors of Safaricom in payments?"
}
```

Response:

```json
{
  "answer": "...",
  "sources": [],
  "warnings": []
}
```

Keep this as a separate mode from SQL.

Important rule:

Do not include private database schema or values in competitor research unless the user explicitly asks for database context.

## Phase 15: Chart Suggestions

Add:

```text
POST /api/v1/ai/chart-suggestions
```

Input:

```json
{
  "columns": [
    {"name": "month", "type": "datetime"},
    {"name": "revenue", "type": "numeric"}
  ],
  "row_count": 120
}
```

Output:

```json
{
  "suggestions": [
    {
      "chart_type": "line",
      "title": "Revenue by Month",
      "x_axis": "month",
      "metrics": ["revenue"],
      "reason": "Time series with a numeric measure."
    }
  ]
}
```

Later, connect these suggestions to Explore or chart creation APIs.

## Phase 16: Testing Plan

Backend unit tests:

```text
tests/unit_tests/ai/
  test_schema_introspector.py
  test_sql_guardrails.py
  test_prompts.py
  test_ai_api.py
```

Frontend tests:

```text
superset-frontend/src/SqlLab/components/AiAssistant/
  AiAssistant.test.tsx
  hooks/useAiChat.test.ts
```

Test the following:

- Feature flag hides/shows assistant
- Missing database shows a useful empty state
- Chat API errors show an error message
- SQL block extraction works
- Insert into editor dispatches the correct SQL Lab action
- Guardrails reject destructive SQL

## Phase 17: Validation Commands

Frontend:

```bash
cd superset-frontend
npm run type
npm run test -- src/SqlLab/components/AiAssistant
npm run lint -- src/SqlLab/components/AiAssistant
```

Backend:

```bash
python3 -m py_compile superset/ai/*.py superset/ai/providers/*.py
pytest tests/unit_tests/ai -q
```

Before pushing:

```bash
git add .
pre-commit run --all-files
```

## Suggested MVP Definition

The first useful version is complete when:

- AI assistant appears in SQL Lab behind a feature flag
- It detects the selected database and schema
- It can summarize available tables
- It can generate read-only SQL from a question
- It can insert generated SQL into the active editor
- It refuses or warns on unsafe SQL
- It has focused unit tests

Do not start with dashboard creation, web research, or global sidebar. Those are phase two features after the SQL Lab assistant is reliable.

## Later Enhancements

- Streaming responses
- Conversation persistence
- Per-user AI usage limits
- Admin audit logs for prompts and generated SQL
- Schema vector search for very large databases
- Dashboard summary mode
- Explore chart improvement mode
- AI-generated dashboard drafts
- Source citations for research answers
- Organization-specific prompt templates

