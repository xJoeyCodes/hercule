"""Run an investigation with the configured Gemini provider."""
import asyncio
import argparse

from app.agent.engine import investigate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query")
    request = parser.parse_args()
    case = asyncio.run(investigate(request.query, emit=lambda event: print(event.message)))
    print(case.final_report.model_dump_json(indent=2))
    if case.status == "failed":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
