# Upesi AI Workspace Post-MVP Plan

This plan starts after the tight MVP is working:

- SQL Lab AI assistant appears behind a feature flag
- It reads the active database and schema
- It can summarize schema metadata
- It can generate read-only SQL
- It can insert SQL into the active editor
- SQL guardrails are in place

The goal of this second plan is to turn that working loop into a fuller AI workspace with research, chart suggestions, dashboard suggestions, richer schema intelligence, and production controls.

## Guiding Principle

Do not add every AI feature into one large chat box. Add capabilities as clear modes that reuse the same backend provider, permissions checks, prompt layer, and frontend message system.

Recommended mode order:

1. Schema intelligence
2. Competitor research
3. Chart suggestions
4. Dashboard suggestions
5. Global AI sidebar
6. Production governance

## Phase 1: Rich Schema Intelligence

Upgrade the MVP schema context from simple table/column metadata to useful analytical context.

Backend files:

```text
superset/ai/schema_introspector.py
superset/ai/schema_relationships.py
superset/ai/schema_cache.py
superset/ai/api.py
```

Add:

- Primary key detection
- Foreign key detection
- Row count estimates where cheap
- Column cardinality estimates where safe
- Metric-like column detection
- Date/time column detection
- Possible join path suggestions
- Cached schema summaries

New endpoint:

```text
GET /api/v1/ai/schema/summary?database_id=&schema=
```

Response shape:

```json
{
  "database_id": 1,
  "schema": "public",
  "tables": [],
  "relationships": [],
  "suggested_metrics": [],
  "suggested_time_columns": []
}
```

Frontend additions:

```text
superset-frontend/src/SqlLab/components/AiAssistant/SchemaExplorer.tsx
superset-frontend/src/SqlLab/components/AiAssistant/TableDetails.tsx
```

UX:

- User can open a schema tab
- User sees tables grouped by likely subject area
- User can click a table and ask AI to explain it
- User can click "Use this table in prompt"

Validation:

```bash
python3 -m py_compile superset/ai/*.py
pytest tests/unit_tests/ai/test_schema_introspector.py -q
npm run test -- src/SqlLab/components/AiAssistant
```

## Phase 2: Competitor Research Mode

Add public web research as a separate mode from database analysis.

Backend files:

```text
superset/ai/research.py
superset/ai/providers/anthropic.py
superset/ai/providers/openai.py
superset/ai/api.py
superset/ai/schemas.py
```

Config:

```python
AI_ENABLE_WEB_RESEARCH = False
AI_RESEARCH_MAX_SOURCES = 8
AI_RESEARCH_REQUIRE_SOURCES = True
```

Endpoint:

```text
POST /api/v1/ai/research
```

Request:

```json
{
  "query": "Who are the top competitors of Safaricom in mobile payments?",
  "region": "Kenya",
  "include_database_context": false
}
```

Response:

```json
{
  "answer": "...",
  "sources": [
    {
      "title": "...",
      "url": "...",
      "publisher": "..."
    }
  ],
  "warnings": []
}
```

Important safety rule:

- Default to `include_database_context: false`
- If the user wants to combine internal data with competitor research, show a clear confirmation step
- Never send raw rows to web-enabled prompts in the first version

Frontend files:

```text
superset-frontend/src/SqlLab/components/AiAssistant/ResearchMode.tsx
superset-frontend/src/SqlLab/components/AiAssistant/SourceList.tsx
```

UX:

- Separate "Research" tab or mode selector
- Input examples:
  - "Compare M-Pesa competitors in Kenya"
  - "Research pricing models for payroll SaaS in East Africa"
  - "Find market trends for logistics analytics"
- Show sources under the answer
- Provide copy/export answer button

Tests:

- Research mode hidden when `AI_ENABLE_WEB_RESEARCH` is false
- API rejects research when config is disabled
- Sources render correctly
- Private schema context is not included unless explicitly requested

## Phase 3: Chart Suggestions From Query Results

After generated SQL can run, use result metadata to suggest visualizations.

Backend files:

```text
superset/ai/chart_suggester.py
superset/ai/api.py
superset/ai/schemas.py
```

Endpoint:

```text
POST /api/v1/ai/chart-suggestions
```

Request:

```json
{
  "columns": [
    {"name": "month", "type": "datetime"},
    {"name": "revenue", "type": "numeric"},
    {"name": "region", "type": "string"}
  ],
  "row_count": 120,
  "sample_rows_enabled": false
}
```

Response:

```json
{
  "suggestions": [
    {
      "chart_type": "line",
      "title": "Revenue by Month",
      "x_axis": "month",
      "metrics": ["revenue"],
      "groupby": [],
      "reason": "A datetime column and numeric measure make this a good time-series chart."
    },
    {
      "chart_type": "bar",
      "title": "Revenue by Region",
      "x_axis": "region",
      "metrics": ["revenue"],
      "groupby": [],
      "reason": "A categorical region column can compare revenue across groups."
    }
  ]
}
```

Implementation notes:

- Start rule-based before using AI for everything
- Use AI to explain and rank suggestions
- Keep output strict JSON
- Validate chart types against Superset-supported viz types

Frontend files:

```text
superset-frontend/src/SqlLab/components/AiAssistant/ChartSuggestions.tsx
superset-frontend/src/SqlLab/components/AiAssistant/ChartSuggestionCard.tsx
```

UX:

- After a query returns results, show "Suggest charts"
- User clicks suggestion
- Open Explore with prefilled form data where possible
- Later: "Create chart draft"

Tests:

- Numeric + datetime returns line chart suggestion
- Categorical + numeric returns bar chart suggestion
- Unsupported chart type is rejected
- Suggestion card opens the expected Explore URL

## Phase 4: Dashboard Suggestions

Once chart suggestions work, group multiple suggested charts into a dashboard plan.

Backend file:

```text
superset/ai/dashboard_suggester.py
```

Endpoint:

```text
POST /api/v1/ai/dashboard-suggestions
```

Request:

```json
{
  "business_goal": "Monitor sales performance",
  "schema_summary": {},
  "available_charts": []
}
```

Response:

```json
{
  "dashboard_title": "Sales Performance Overview",
  "sections": [
    {
      "title": "Revenue Trends",
      "charts": []
    }
  ],
  "recommended_filters": ["date", "region"],
  "reason": "..."
}
```

Start as a planning assistant, not automatic dashboard creation.

UX:

- User asks: "Design a dashboard for sales performance"
- AI returns a dashboard outline
- User can create each chart manually or start a draft

Later enhancement:

- Create dashboard draft using existing Superset APIs
- Add charts to draft dashboard
- Let user review before saving

## Phase 5: Move From SQL Lab Panel To Global AI Sidebar

After SQL, schema, research, and chart modes work in SQL Lab, extract the assistant into a reusable feature.

New frontend structure:

```text
superset-frontend/src/features/ai/
  AiSidebar.tsx
  AiProvider.tsx
  AiButton.tsx
  types.ts
  hooks/
    useAiContext.ts
    useAiChat.ts
    useCurrentSupersetContext.ts
  modes/
    SqlMode.tsx
    SchemaMode.tsx
    ResearchMode.tsx
    ChartMode.tsx
    DashboardMode.tsx
```

Mount points:

```text
superset-frontend/src/SqlLab/index.tsx
superset-frontend/src/explore/components/ExploreViewContainer/index.tsx
superset-frontend/src/dashboard/containers/DashboardPage.tsx
superset-frontend/src/pages/DatasetList/index.tsx
```

Context detection:

- SQL Lab: active database, schema, query editor
- Explore: current datasource, form data, chart type
- Dashboard: dashboard id, filters, visible charts
- Dataset page: dataset id, columns, metrics

UX:

- Floating `Upesi AI` button
- Right-side drawer
- Mode tabs based on current page context
- SQL mode visible only when a SQL editor context exists
- Dashboard mode visible only on dashboards

## Phase 6: Streaming Responses

Once the API and UI are stable, add streaming.

Backend:

- Add streaming endpoint or streaming option
- Use server-sent events if easiest
- Keep non-streaming endpoint as fallback

Frontend:

- Render partial assistant messages
- Add cancel button
- Handle disconnects gracefully

Avoid streaming in early MVP because it complicates error handling and tests.

## Phase 7: Conversation Persistence

Add saved AI sessions only after the assistant is useful.

Possible model:

```text
AiConversation
  id
  uuid
  user_id
  context_type
  context_id
  created_on
  changed_on

AiMessage
  id
  conversation_id
  role
  content
  metadata_json
  created_on
```

Use UUIDs for public IDs.

Add endpoints:

```text
GET    /api/v1/ai/conversations
POST   /api/v1/ai/conversations
GET    /api/v1/ai/conversations/<uuid>
DELETE /api/v1/ai/conversations/<uuid>
```

Do not persist secrets, raw credentials, or unnecessary row-level data.

## Phase 8: Admin Controls And Governance

Add admin settings before production use.

Controls:

- Enable/disable AI globally
- Enable/disable web research
- Allowed providers
- Allowed models
- Max tokens per request
- Max requests per user per day
- Role-based AI access
- Audit logging

Audit fields:

- user id
- endpoint
- database id
- schema
- model
- token estimate if available
- status
- duration
- error message

Do not store full prompts by default unless an admin explicitly enables it.

## Phase 9: Cost And Rate Controls

Add a lightweight usage tracker.

Suggested model:

```text
AiUsageLog
  id
  user_id
  provider
  model
  request_type
  input_tokens
  output_tokens
  estimated_cost
  created_on
```

Add daily limits:

```python
AI_DAILY_REQUEST_LIMIT_PER_USER = 100
AI_DAILY_TOKEN_LIMIT_PER_USER = 200000
```

When limit is reached, return a clear API error and show a friendly UI message.

## Phase 10: Security Review Checklist

Before production:

- Confirm only authorized schemas/tables are exposed to AI
- Confirm raw query results are not sent unless explicitly enabled
- Confirm destructive SQL is blocked
- Confirm AI SQL is never auto-run
- Confirm web research does not receive private schema context by default
- Confirm API keys are environment-only
- Confirm AI endpoints require authentication
- Confirm feature flag disables the UI and API
- Confirm usage is rate-limited
- Confirm audit logging exists

## Phase 11: Validation Commands

Frontend:

```bash
cd superset-frontend
npm run type
npm run test -- src/features/ai
npm run test -- src/SqlLab/components/AiAssistant
npm run lint -- src/features/ai src/SqlLab/components/AiAssistant
```

Backend:

```bash
python3 -m py_compile superset/ai/*.py superset/ai/providers/*.py
pytest tests/unit_tests/ai -q
pytest tests/integration_tests/ai -q
```

Before pushing:

```bash
git add .
pre-commit run --all-files
```

## Final Product Shape

When this post-MVP plan is complete, Upesi AI should feel like a serious analytics assistant:

- In SQL Lab, it writes safe SQL from questions
- In schema mode, it explains the database structure
- In research mode, it finds public competitor information with sources
- In chart mode, it suggests useful visualizations from results
- In dashboard mode, it proposes dashboard plans
- In admin settings, AI can be controlled, limited, audited, and disabled

