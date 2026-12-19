# kiboUp Cloudstack AI assistant: API contract

Contract between `sld-api-backend` (assistant + dashboards contexts) and the web
(`web/`). Every assistant path is under `/api/v2/workspaces/{ws}` (the paths below
start at `/assistant`), authenticated like the rest of v2 (`Authorization: Bearer <JWT
| sld_ API key>`; a role-capped key is refused); a missing or invalid credential
answers `401` and a workspace the caller is not in answers `404`. JSON field names are `snake_case` except inside the
AG-UI stream, which follows AG-UI 1.0 (`camelCase`).

Errors use the platform shape: `{"detail": "<message>"}` with `400/401/403/404/409/422`.

Every member, read-only roles included, may call every endpoint below, writes
included: they only touch the caller's own assistant state.

---

## 1. Chat (AG-UI over SSE)

### `POST /assistant/agui`

Body: AG-UI `RunAgentInput` (what `@ag-ui/client` `HttpAgent` sends):

```json
{
  "threadId": "t-123", "runId": "r-456",
  "messages": [
    {"id": "m1", "role": "user", "content": "Why did deployment 42 fail?"},
    {"id": "m2", "role": "assistant", "content": "..."},
    {"id": "m3", "role": "user", "content": "And how do I fix it?"}
  ],
  "tools": [], "context": [], "state": {}, "forwardedProps": {}
}
```

- Only `user` and `assistant` messages with string content are kept. The last one
  must be `user` (else `422`/`400` before any streaming).
- The conversation is namespaced per user on the agent side; two users with the
  same `threadId` never share a session.
- `403` before streaming when the assistant's data identity can see squads the
  caller cannot (see "Scope" below). `503` when the assistant is not configured.
- The turn runs on the caller's own model connection (`GET`/`PUT`/`DELETE
  /assistant/connection`). Without one the stream ends in `RUN_ERROR` with the code
  `MODEL_NOT_CONNECTED`. The stream is the same whichever model answers.

Response: `200`, `Content-Type: text/event-stream`. Each event is one line
`data: <json>\n\n`. Events, in order of appearance:

| `type` | Fields | When |
|---|---|---|
| `RUN_STARTED` | `threadId`, `runId` | always first |
| `TEXT_MESSAGE_START` | `messageId`, `role: "assistant"` | a text stretch begins |
| `TEXT_MESSAGE_CONTENT` | `messageId`, `delta` | text token(s) |
| `TEXT_MESSAGE_END` | `messageId` | before a tool call, or at the end |
| `TOOL_CALL_START` | `toolCallId`, `toolCallName` | a tool starts |
| `TOOL_CALL_ARGS` | `toolCallId`, `delta` | JSON string of the arguments (omitted when there are none) |
| `TOOL_CALL_END` | `toolCallId` | right after START/ARGS |
| `TOOL_CALL_RESULT` | `messageId`, `toolCallId`, `content`, `role: "tool"` | the tool finished |
| `RUN_FINISHED` | `threadId`, `runId` | success, always last |
| `RUN_ERROR` | `message`, `code` | failure, always last (instead of `RUN_FINISHED`) |

Notes:

- `TOOL_CALL_ARGS.delta` is a **preview** of the arguments, not the full call:
  when it is not JSON it arrives wrapped as `{"preview": "<text>"}`. Do not render
  from the arguments.
- `TOOL_CALL_RESULT.content` is the tool's result as a string (JSON for the UI
  tools below). A failed tool still sends a result; its content is the error text.
- `toolCallName` is the bare tool name (the agent's MCP prefix `mcp__sld__` is
  stripped).
- `RUN_ERROR.code`: `ASSISTANT_FAILED` (generic, incl. "the run was stopped",
  "stopped answering before finishing") or `MODEL_UNAVAILABLE` (the LLM endpoint
  refused: missing/expired key or no access to the model).
- Closing the stream (client abort) stops the agent's run server-side.

### `POST /assistant/runs/{run_id}/stop`

kiboUp Cloudstack AI addition (not in the original design, where only a client abort stops a run).
`run_id` is the AG-UI `runId` the caller started. `204` when a run of the caller
was stopped, `404` when there is no live run with that id for the caller.
Aborting the SSE request has the same effect and remains the primary way.

### UI tools rendered by the web (bare names)

The web draws these tool calls from `TOOL_CALL_RESULT.content` (JSON). Every other
tool is a data lookup and needs no renderer.

`ui_propose_chart` — a chart the person can add to a dashboard with one click:

```json
{"spec": <ChartSpec>, "table": <ChartTable>}
```

"Add to dashboard" = `POST /api/v2/workspaces/{ws}/dashboards/{dashboard_id}/charts`
with `spec` (pick a dashboard with `editable: true`; create one with
`POST …/dashboards` if none). The table was computed as the asking user; to redraw
it later, call `POST …/dashboards/chart-data` with the spec as the person.

`ui_ask_choice` — one question answered with a click; the picked option is sent as
the next user message:

```json
{"question": "Which failure first?", "options": ["prod-vpc", "staging-eks"], "status": "…"}
```

`status` tells the model the card is already on screen and to wait. If it still asks the
same question twice in one answer, the web draws only the first card.

`ui_propose_stack` — a stack composed from Terraform modules, drawn as a pipeline on
`/create` and in the chat:

```json
{"action": "propose_stack", "spec": {"name": "files", "cloud": "gcp", "modules": []},
 "stack_name": "gcp_files", "official": true, "modules": [], "project": "team",
 "environment": "dev", "status": "…"}
```

It writes nothing. The web saves, plans and applies with the person's own session. It goes
as far as the plan by itself only when every module is official; applying always needs a
click ([ADR 0001](adr/0001-the-assistant-proposes-the-person-executes.md)).

`ui_surface` — an A2UI 1.0 surface (catalog `sld/assistant/v1`):

```json
{"title": "New schedule", "messages": [
  {"version": "1.0", "createSurface": {"surfaceId": "<id>", "catalogId": "sld/assistant/v1"}},
  {"version": "1.0", "updateComponents": {"surfaceId": "<id>", "components": [ ... ]}},
  {"version": "1.0", "updateDataModel": {"surfaceId": "<id>", "path": "/", "value": { ... }}}
]}
```

Catalog components: `Text, Icon, Row, Column, List, Card, Tabs, Modal, Divider,
Button, TextField, CheckBox, ChoicePicker, Slider, DateTimeInput, DataTable, Kpi`
(same properties as the A2UI basic catalog) plus `Chart`: `{"id", "component":
"Chart", "spec": <ChartSpec>, "chart": {"spec": <ChartSpec>, "table": <ChartTable>}}`
(the server fills `chart`; at most 4 per surface).

UI actions — the web runs them for the person (live results only, never on history
replay) and shows a small card ("Te llevo a …" with a link). Nothing changes on the
server; destructive actions are never UI actions. Each result is one of:

```json
{"action": "navigate", "path": "/deploys/42?panel=logs", "title": "vpc-dev"}
{"action": "toggle_theme", "theme": "dark"}
{"action": "highlight", "target": "destroy"}
```

| Tool | Arguments | Result |
|---|---|---|
| `ui_navigate` | `path`, `title?` | `navigate` to an allowlisted page (no query) |
| `ui_open_deployment` | `id?` or `name?` | `navigate` to `/deploys/{id}` |
| `ui_filter_deployments` | `status?` (board column), `environment?`, `query?`, `cloud?` (provider tab), `engine?` | `navigate` to `/deploys?status=&env=&q=&cloud=&engine=` |
| `ui_open_panel` | `panel` (logs, outputs, resources), `id?` or `name?` | `navigate` to `/deploys/{id}?panel=` |
| `ui_toggle_theme` | `theme?` (light, dark; none flips) | `toggle_theme` |
| `ui_highlight` | `target` (a deployment button) | `highlight` |
| `ui_overview_add_chart` | `spec` (no `kpi`; `map` = deployments by region) | `overview_add_chart` |
| `ui_overview_remove_chart` | `chart` (id or title words) | `overview_remove_chart` |
| `ui_overview_move_chart` | `chart`, `position` (1 = first) | `overview_move_chart` |
| `ui_overview_color_chart` | `chart`, `color?` (`#rrggbb` or theme token; none resets) | `overview_color_chart` |

The Overview actions are the exception to "nothing changes on the server": the tool
reads the Overview (the workspace's insight board, `list_overview_charts`) and checks
the request, and the web saves it live through `/api/v2/workspaces/{ws}/dashboards`
with the person's own session, so the API's `dashboards:write` (workspace-wide for that
board) decides. The MCP never writes: delegated calls stay read-only. Each action touches
one chart. Additions, moves and recolours apply at once and their card offers «Deshacer»
(restores the state before the change); a removal only shows «Aplicar» / «Cancelar» and
nothing is removed without that click, so text the model read cannot drop charts.

The page allowlist lives in `sld-mcp/ui_actions.py` (`ROUTES`) and
`web/features/assistant/lib/app-routes.ts` (`APP_ROUTES`); change both together. The
web checks every action again and ignores (and logs) unknown or invalid ones.

Every string in a surface (components, data model, title), a choice and a chart spec
is **plain text**: the server refuses Markdown links or images, URLs
(`http(s)://`, `//`, `data:`, `javascript:`) and HTML tags. The web must still render
A2UI `Text` and every other A2UI string as plain text (never Markdown or HTML), as
defence in depth; chart rows are kiboUp Cloudstack AI data and are rendered as plain labels too. A `Button.action` is always
`{"event": {"name": "<visible answer, ≤80 chars>", "context": {...}}}`: the web sends
`name` as the next user message, with the resolved `context` as JSON after it.

---

## 2. Conversation history (per user, private)

The web saves the conversation after each run; the server keeps the 7 most recent
per user (saving one more deletes the least recently updated).

| Method & path | Body | Response |
|---|---|---|
| `GET /assistant/conversations` | — | `200` `[ConversationSummary]`, newest first |
| `GET /assistant/conversations/{id}` | — | `200` `Conversation`, `404` if not the caller's |
| `PUT /assistant/conversations/{id}` | `ConversationIn` | `200` `ConversationSummary` (creates or replaces) |
| `DELETE /assistant/conversations/{id}` | — | `204`, `404` if not the caller's |

`{id}` matches `^[A-Za-z0-9_-]{1,64}$` (use the AG-UI `threadId`).

```text
ConversationSummary = {id: str, title: str, updated_at: datetime}
Conversation        = ConversationSummary + {messages: [Message]}
ConversationIn      = {title: str (1-120), messages: [Message] (1-100)}
Message  = {id: str(1-128), role: "user"|"assistant"|"tool", content: str (≤16000),
            tool_calls: [{id, name, arguments: str (≤16000)}] (≤20),
            tool_call_id?: str, error?: str (≤2000)}
```

The whole conversation holds at most 200 000 characters (`422` beyond).

---

## 3. Notices (inbox)

Generated from kiboUp Cloudstack AI data by the server (refreshed at most once a minute, when the
inbox is read). A notice belongs to a squad; the caller sees the notices of their
squads (admins: all). Read/dismissed state is per user.

| Method & path | Response |
|---|---|
| `GET /assistant/notices?kind=&severity=&status=&state=&limit=50&cursor=` | `200` `{items: [Notice], next_cursor: str \| null}` |
| `GET /assistant/notices/unread` | `200` `{unread: int}` (open, neither read nor dismissed) |
| `GET /assistant/notices/{id}` | `200` `Notice`, `404` outside the caller's squads |
| `PUT /assistant/notices/{id}/state` body `{state}` | `200` `Notice` |

Without `state`, dismissed notices are hidden; `state=dismissed` lists only those.
`limit` 1-100, `cursor` is opaque (pass `next_cursor` back).

```text
Notice = {id: str, kind: Kind, severity: "info"|"warning"|"high",
          status: "open"|"resolved", state: "unread"|"read"|"dismissed",
          squad: str, title: str, body: str,
          evidence: [{label: str, href: str}], facts: {...},
          first_seen: datetime, last_seen: datetime, resolved_at: datetime|null}
Kind = "failed_deployment" | "drift_detected" | "policy_violation"
     | "schedule_run_failed" | "cost_spike"
```

`evidence[].href` are web paths: `/deployments/{id}`, `/policies/{id}`,
`/schedules/{id}`, `/stacks/{stack_name}`. `facts` per kind:

- `failed_deployment`: `deploy_id, name, stack, environment, action, task_id`
- `drift_detected`: `deploy_id, name, stack, environment, checked_at`
- `policy_violation`: `policy_id, name, mode, matched, acted, run_id`
- `schedule_run_failed`: `schedule_id, action, target_kind, target_id, run_status, detail`
- `cost_spike`: `stack, monthly, baseline, delta, currency`

A notice resolves by itself when its cause is gone (the deployment's last run
succeeds, drift clears, …) and reopens if it comes back.

---

## 4. Companion look (per user)

| Method & path | Body | Response |
|---|---|---|
| `GET /assistant/look` | — | `200` `Look` (defaults if never set) |
| `PUT /assistant/look` | `Look` | `200` `Look` |

```text
Look = {type: "clover"|"flower"|"triangle"|"square"|"blob"|"ghost"|"circle"|"drop"
              |"star"|"droid"|"mech"|"alien"|"hexagon"|"cat"|"cloud"|"pill"|"pebble"
              |"puddle" = "circle",
        color: "theme" | "#rrggbb" = "theme"}
```

---

## 5. Dashboards

A dashboard belongs to a squad (`"*"` = everyone). The caller sees dashboards of
their squads plus `"*"`; they may change those of their own squads (admins: all).
The seeded default dashboard (`kind: "insight"`, squad `"*"`) is created at startup
if missing; only admins change it. Chart data is always computed with the caller's
scope.

| Method & path | Body | Response |
|---|---|---|
| `GET /dashboards/` | — | `200` `[Dashboard]` |
| `POST /dashboards/` | `{name, squad?}` | `201` `Dashboard` (`squad` defaults to the caller's first) |
| `GET /dashboards/{id}` | — | `200` `Dashboard` |
| `PATCH /dashboards/{id}` | `{name}` | `200` `Dashboard` |
| `DELETE /dashboards/{id}` | — | `204` (`409` for the insight dashboard) |
| `POST /dashboards/{id}/charts` | `ChartSpec` | `201` `Chart` |
| `PUT /dashboards/{id}/charts/{chart_id}` | `ChartSpec` | `200` `Chart` |
| `DELETE /dashboards/{id}/charts/{chart_id}` | — | `204` |
| `PUT /dashboards/{id}/layout` | `{layouts: {chart_id: Layout}}` | `200` `Dashboard` |
| `POST /dashboards/data` | `{spec: ChartSpec, filters?: {dim: [str]}}` | `200` `ChartTable` |

`403` when the caller may not change the dashboard, `404` when they cannot see it.

```text
Dashboard = {id: str, name: str, squad: str, kind: "insight"|null,
             editable: bool, charts: [Chart]}
Chart     = {id: str, spec: ChartSpec, layout: Layout}
Layout    = {x: 0-11, y: 0-500, w: 1-12, h: 1-20}
ChartSpec = {type: "bar"|"line"|"area"|"pie"|"table"|"kpi",
             title: str (≤120) = "",
             query: ChartQuery,
             options: {stacked: bool=false, horizontal: bool=false,
                       show_values: bool=false, donut: bool=true,
                       sort: "value_desc"|"value_asc"|"category"|null}}
ChartQuery = {metric: Metric, dimension: Dimension|null = null,
              grain: "day"|"week"|"month"|null = null,
              period: "last_7_days"|"last_30_days"|"last_90_days"|"year_to_date"
                      |"all_time" = "last_30_days",
              filters: {Dimension: [str]} = {}, limit: 1-50 = 10}
ChartTable = {columns: [str], rows: [[str|number|null]],
              category_column: str, value_columns: [str], group_column: str|null}
```

Metrics and the dimensions each accepts:

| `metric` | Value | Dimensions | Time |
|---|---|---|---|
| `deployments` | count of deployments | `squad, environment, stack, provider, status, drift` | `created_at` |
| `runs` | count of plan/apply/destroy runs | `squad, environment, stack, provider, status, action` | run start |
| `failures` | count of failed runs | `squad, environment, stack, provider, action` | run start |
| `apply_duration` | average run duration, minutes | `squad, environment, stack, provider, action` | run start |
| `cost` | sum of estimated monthly cost (USD) | `squad, environment, stack, provider` | snapshot (no grain, period ignored) |

`status` of a deployment = the status of its latest run (`SUCCESS`, `FAILURE`,
`PENDING`, `STARTED`, …). Rules: `kpi` takes no dimension and no grain; `pie` needs
a dimension and no grain; `line`/`area` need a grain. Rows come in long format:

- no grain: columns `[dimension, value]` (or `["total", value]` for `kpi`).
- with grain: columns `["period", value]`, or `["period", dimension, value]` with
  `group_column = dimension` (one series per value).

`value` is the metric name (`deployments`, `runs`, …). Period buckets are ISO dates
(`YYYY-MM-DD`; the first day of the week / month).

---

## Scope of the assistant's data

The agent reads kiboUp Cloudstack AI only through `sld-mcp`, and only with the turn's own pass:
the workspace's assistant credential plus the asking user's delegation (signed
by the API with `SLD_MCP_DELEGATION_KEY`, carrying the projects the user may
read whole and the single environments they reach). MCP answers the
intersection of the two: rows with an environment (deployments, scans) open to
both, tasks follow their deployment, rows with a project only (stacks,
workflows) stay closed to environment bindings, as in `/api/v2`.

MCP's HTTP tools (`platform_get`, charts, dashboards, the Overview tools) call
`/api/v2/workspaces/{ws}/…` of the pass's own workspace, so v2 bindings apply,
environment bindings included. The API takes the pair there on a closed list of
reads (`src/assistant/infrastructure/delegated_v2.py`, equal to
`sld-mcp/api_catalog.py`); any other route answers `403`, another workspace
`404`. v1 still honours only v1 squads: a person invited through v2 sees
nothing in v1, which is why the assistant no longer reads it. There is no global agent key:
a turn without a pass answers `503` before any runtime starts.
