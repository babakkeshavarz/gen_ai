from __future__ import annotations

import argparse
import json
import logging
from dataclasses import asdict

from .models import TaskRequest
from .service import WeatherAgent


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Fetch city temperatures with an agentic weather client.")
    parser.add_argument("cities", nargs="*", help="City names, for example Vancouver Toronto Tokyo")
    parser.add_argument("--command", help="Natural-language command to parse")
    parser.add_argument("--unit", choices=["C", "F"], help="Temperature unit")
    parser.add_argument("--country-code", help="Preferred country code for geocoding, for example CA or US")
    parser.add_argument("--only-country", help="Filter results by country code after retrieval")
    parser.add_argument("--min-temp-c", type=float, help="Keep only results above this Celsius temperature")
    parser.add_argument("--sort", choices=["warmest", "coldest"], help="Sort results")
    parser.add_argument("--top", type=int, help="Return only the first N results after sorting")
    parser.add_argument("--allow-low-confidence", action="store_true", help="Allow ambiguous low-confidence matches")
    parser.add_argument("--json", action="store_true", help="Print raw JSON results")
    parser.add_argument("--debug", action="store_true", help="Enable debug logging")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    logging.basicConfig(level=logging.DEBUG if args.debug else logging.INFO)

    agent = WeatherAgent()
    if args.command:
        results = agent.run_task(raw_command=args.command)
    else:
        request = TaskRequest(
            cities=args.cities,
            unit=args.unit,
            country_code=args.country_code,
            only_country_filter=args.only_country,
            min_temp_c=args.min_temp_c,
            sort_desc=args.sort == "warmest",
            top_n=args.top,
            allow_low_confidence=args.allow_low_confidence,
        )
        results = agent.run_task(request=request)

    if args.json:
        print(json.dumps([asdict(item) for item in results], indent=2, ensure_ascii=False))
        return

    print(agent.summarize_results(results))


if __name__ == "__main__":
    main()
