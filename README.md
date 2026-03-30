# Weather Agent

A production-style Python weather agent that pulls temperatures for a list of cities from the internet using the Open-Meteo APIs.

It is built to be more than a simple loop over HTTP requests. The project includes a task parser, retries with backoff, in-memory TTL caching, concurrent execution, SQLite persistence, alerting, structured result models, and a CLI.

## Features

- Resolve city names to coordinates with ambiguity handling
- Fetch current temperature, apparent temperature, wind speed, and weather code
- Retry transient HTTP failures with exponential backoff
- Fall back to hourly weather when current weather is unavailable
- Cache geocoding and weather lookups in memory with TTLs
- Save every run to SQLite for auditability and change detection
- Raise simple alerts, such as freezing temperatures or large changes since the last run
- Parse simple natural-language commands like:
  - `Get me temperatures for Vancouver, Toronto, and Tokyo in Fahrenheit`
  - `Give me the warmest three`
  - `Only Canadian cities above 5 C`
- Run lookups concurrently for better performance on larger city lists
- Offer both human-readable output and JSON output

## Why this is closer to production code

Compared with a single-file prototype, this version has:

- modular package structure
- typed models and clear separation of concerns
- centralized settings
- repository class for persistence
- parser class for task interpretation
- client class for API communication
- service layer for orchestration
- CLI entry point
- basic tests for parsing logic

## Project structure

```text
weather_agent_project/
├── main.py
├── pyproject.toml
├── requirements.txt
├── README.md
├── tests/
│   └── test_parser.py
└── weather_agent/
    ├── __init__.py
    ├── cache.py
    ├── cli.py
    ├── config.py
    ├── errors.py
    ├── models.py
    ├── open_meteo.py
    ├── parser.py
    ├── service.py
    ├── storage.py
    └── utils.py
```

## Data source

This project uses the official Open-Meteo APIs:

- Geocoding API docs: https://open-meteo.com/en/docs/geocoding-api
- Weather Forecast API docs: https://open-meteo.com/en/docs

## Requirements

- Python 3.10+
- `requests`

## Installation

### Option 1: local install

```bash
git clone <your-repo-url>
cd weather_agent_project
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Option 2: editable install

```bash
git clone <your-repo-url>
cd weather_agent_project
python -m venv .venv
source .venv/bin/activate
pip install -e .
```

## Quick start

### CLI with explicit city list

```bash
python main.py Vancouver Toronto Tokyo --unit C --sort warmest
```

### CLI with natural-language command

```bash
python main.py --command "Get me temperatures for Vancouver, Toronto, Tokyo, and Paris in Fahrenheit and give me the warmest three"
```

### JSON output

```bash
python main.py Vancouver Toronto Tokyo --unit C --json
```

## Python usage

```python
from weather_agent import WeatherAgent, TaskRequest

agent = WeatherAgent()

request = TaskRequest(
    cities=["Vancouver", "Toronto", "Tokyo", "Paris"],
    unit="C",
    sort_desc=True,
)

results = agent.run_task(request=request)
print(agent.summarize_results(results))
```

### Natural-language task example

```python
from weather_agent import WeatherAgent

agent = WeatherAgent()
results = agent.run_task(
    raw_command="Get me temperatures for Vancouver, Toronto, Tokyo, and Paris in Fahrenheit and give me the warmest three"
)
for item in results:
    print(item.query, item.temperature, item.unit)
```

## Configuration

Settings are defined in `weather_agent/config.py`.

Main options include:

- API endpoints
- timeout
- retry count
- backoff base seconds
- max workers
- default unit
- default country code
- minimum confidence threshold
- cache TTLs
- SQLite database path

Example:

```python
from weather_agent import WeatherAgent, AgentSettings

settings = AgentSettings(
    timeout_seconds=20,
    max_retries=4,
    max_workers=12,
    default_country_code="CA",
)
agent = WeatherAgent(settings=settings)
```

## How the agent works

1. Normalize and deduplicate input cities.
2. Resolve each city with the Geocoding API.
3. Rank candidate matches by name quality, preferred country, and population.
4. Reject very low-confidence matches unless explicitly allowed.
5. Fetch current weather for the selected coordinates.
6. Fall back to hourly weather if the current weather block is unavailable.
7. Validate suspicious temperature values.
8. Save the result to SQLite.
9. Compare with the last stored value and generate alerts when appropriate.
10. Filter, sort, and trim results according to the task request.

## Example output

```text
Vancouver -> Vancouver, British Columbia, Canada: 11.4 °C | confidence=0.73
Tokyo -> Tokyo, Tokyo, Japan: 17.8 °C | confidence=0.68
Paris -> Paris, Île-de-France, France: 14.2 °C | confidence=0.65
Toronto -> Toronto, Ontario, Canada: 8.3 °C | confidence=0.73
```

## Persistence

Results are stored in a local SQLite database called `weather_agent.db` by default.

This is useful for:

- historical comparisons
- simple alerting
- debugging
- reproducibility of runs

## Testing

Run the parser tests with:

```bash
pytest
```

## Suggested next improvements

If you want to push this further, the next useful upgrades would be:

- async HTTP with `httpx`
- richer observability with structured logging
- metrics and tracing
- more robust natural-language parsing
- scheduled monitoring jobs
- configurable alert rules
- Docker packaging
- CI pipeline for tests and linting
- provider abstraction for multiple weather sources

## Notes

- The geocoding layer is heuristic by design. Ambiguous names like `London` can still resolve to an unintended location unless a preferred country code is provided.
- SQLite works well for local use and small tools. For multi-user or server deployments, a more robust database would be better.
- The parser is intentionally lightweight. It handles a practical subset of commands, not full conversational language.

## License

Add your preferred license here.
