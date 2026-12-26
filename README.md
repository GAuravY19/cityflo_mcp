# Cityflo Route Review MCP Server

This project is an MCP server for Priya's weekly Cityflo route review.

The operational question is:

> Which routes were actually late this week, by how much, and which three were worst?

The server is intentionally built around a stronger principle than a simple
"more than 15 minutes late" rule:

> Not every delay is a route fault, and not every delay should be charged to a
> depot. Riders still experience the delay, but route accountability must
> distinguish recurring route performance from documented external disruption.

The server therefore reports both rider impact and route-attributable lateness.

## What the server does

```text
Load files
  → validate raw rows
  → normalize timestamps and schedules
  → calculate raw trip lateness
  → interpret operational events with Gemini
  → apply only defensible event adjustments
  → aggregate routes and daily consistency
  → ask Gemini for final evidence-grounded verdicts
  → write DECISION.md and decisions.jsonl
  → return structured MCP output
```

The deterministic calculation layer supplies the facts. Gemini supplies the
context interpretation and final decision narrative. Gemini is not allowed to
invent trip IDs, route IDs, timestamps, or metrics; every cited fact is checked
against the deterministic evidence before it reaches the decision record.

## Input files

The server reads these files from `data/`:

| File | Purpose |
|---|---|
| `trips.csv` | GPS-derived trip records for the review week |
| `schedule_v2.csv` | Revised runtimes required by REC-114 |
| `ops_log.txt` | Free-text operational context such as diversions, weather, and incidents |

`DATA_GUIDE.md` documents the input columns. `HANDOFF.md` contains Priya's
business request and the two signed-off operating directives.

## Running the MCP server

Create or update `.env`:

```env
GEMINI_API_KEY=your_google_ai_studio_key
GEMINI_MODEL=gemini-3.5-flash-lite
```

The API key is loaded only from the local ignored `.env` file. Never commit it.

Start the local stdio MCP server:

```powershell
.\venv\Scripts\python.exe -m cityflo_mcp.server --transport stdio
```

Stdio is the intended transport for this take-home: the AI host launches the
server as a subprocess and communicates with it through MCP. No deployed server
is required.

## MCP tools

### `analyze_route_review`

Runs the complete pipeline and returns:

- One final verdict per route
- Passenger lateness statistics
- Adjusted route-attributable lateness statistics
- Daily consistency metrics
- The model-selected worst-three ranking
- Data-quality counts
- Unapplied operational events
- The final Gemini adjudication
- Paths to the regenerated decision artifacts

Important inputs:

```json
{
  "use_llm_context": true,
  "use_ai_verdict": true,
  "late_threshold_min": 5.0,
  "top_n": 3,
  "transcript_decisions": []
}
```

For deterministic local testing without Gemini:

```json
{
  "use_llm_context": false,
  "use_ai_verdict": false
}
```

### `get_route_evidence`

Returns route-level evidence for review or debrief:

- Scheduled departure and actual arrival
- Raw lateness
- Passenger delay
- Applied runtime and runtime source
- Event adjustment and event ID
- Adjusted lateness
- Adjustment reason
- Route-specific excluded trips

### `get_data_quality`

Returns validation findings without calling Gemini:

- Loaded row counts
- Usable and excluded rows
- Invalid timestamp counts
- Unusual timezone offsets
- Duplicate IDs
- Excluded trip IDs and quality flags

## Lateness calculation

### 1. Applicable schedule

For each trip, the server first determines the runtime used for comparison:

```text
applicable_runtime =
    schedule_v2 runtime when REC-114 applies
    otherwise scheduled_runtime_min from trips.csv
```

The revised schedule is selected by route and effective date. The source is
returned explicitly as either `trips.csv` or `schedule_v2.csv / REC-114`.

### 2. Raw trip lateness

```text
scheduled_arrival = scheduled_departure + applicable_runtime

raw_lateness_min = actual_arrival - scheduled_arrival

passenger_delay_min = max(raw_lateness_min, 0)
```

`raw_lateness_min` remains signed for auditability. Early arrivals can be
negative. `passenger_delay_min` is the rider-facing value and floors early
arrivals at zero.

### 3. Operational-event adjustment

Gemini reads the operations log and extracts structured events, such as:

- Waterlogging and a western-corridor diversion
- A city-wide festival crowd surge
- Driver no-shows
- Vehicle swaps

The model returns event date, time window, scope, cause, confidence, and any
explicitly reported delay amount.

The deterministic adjustment layer applies an event only when it has:

- A matching date
- A usable time window
- A numeric fixed estimate
- A resolvable scope

For an applicable event:

```text
adjusted_lateness_min =
    max(raw_lateness_min - event_adjustment_min, 0)
```

Qualitative events are retained as context but do not receive invented numeric
adjustments. A corridor event is not applied to routes unless the event
explicitly names the routes or the caller supplies a route-to-corridor mapping.
This prevents the server from guessing who is responsible.

### 4. Three route-level requirements

The server calculates three separate views.

#### Passenger impact

This answers:

> How late were riders actually made to arrive?

For each route:

- Passenger median delay
- Passenger p90 delay
- Passenger late-trip rate

The default passenger late-trip threshold is five minutes.

#### Route-attributable lateness

This answers:

> How much lateness remains attributable to the route after documented external events are considered?

For each route:

- Adjusted median lateness
- Adjusted p90 lateness
- Adjusted late-trip rate

This is the primary view for depot accountability and the worst-three ranking.

#### Reliability and consistency

This answers:

> Is the route repeatedly late, or did one bad day drive the result?

For each route and day, the server calculates daily adjusted medians and daily
late-trip rates. It then reports:

- Persistent late days
- Observed days
- Worst-day share
- Supporting trip IDs

## Route verdict and ranking rules

The default route classification is:

```text
late:
    adjusted median > 5 minutes
    AND adjusted late-trip rate >= 30%
    AND persistent late days >= 2

not_late:
    adjusted median <= 5 minutes
    AND adjusted late-trip rate < 30%

borderline:
    all other cases
```

The deterministic ranking order is:

1. Adjusted median lateness, descending
2. Adjusted late-trip rate, descending
3. Adjusted p90 lateness, descending
4. Persistent late days, descending
5. Usable trip count, descending

Gemini receives these metrics and the selected trip evidence, then makes the
final committed verdict. It may classify a route differently from the default
rule, but it must explain why and cite supplied evidence.

For every worst-three or borderline route, the final adjudication must include:

- The rule used
- A breaking trip or route case
- The cost and who pays
- What would change the decision
- A rationale
- Supporting trip IDs

## Data-quality policy

The server fails closed on rows that cannot support safe time arithmetic. It
does not silently discard them.

Examples of retained quality information include:

- Invalid timestamps such as `08:60`
- Arrivals before scheduled departure
- Unusual device timezone offsets
- Duplicate trip IDs
- Invalid schedule runtimes or effective dates

Excluded rows remain available through `get_data_quality` and are counted in
the final decision record.

## Reproducible artifacts

Every `analyze_route_review` call overwrites:

- `DECISION.md` — generated from the current validated Gemini adjudication and
  current route evidence
- `decisions.jsonl` — recreated from transcript-backed decisions supplied in
  the request

The server does not fabricate transcript quotes or anchors. To populate
`decisions.jsonl`, pass exact transcript entries:

```json
{
  "decision": "The exact decision made",
  "quote": "The exact words sent to the agent",
  "anchor": "turn 14"
}
```

The raw session transcript is exported separately from the AI-agent host and
submitted with the public repository. It is not reconstructed by the MCP
server.

## Testing

Run the complete test suite:

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -v
```

The tests cover file loading, validation, preprocessing, raw lateness,
schedule overrides, event adjustments, route analysis, artifact regeneration,
and MCP tool behavior.
