"""CLI entry point.

Usage:
  python cli.py --linkedin https://www.linkedin.com/in/jane-doe/
  python cli.py --text "Jane Doe, VP Eng at Acme. Building real-time data..."
  python cli.py --file leads/jane.txt
"""

from __future__ import annotations

import argparse
import sys

from dotenv import load_dotenv

from src import lead_parser
from src.agent import run
from src.logger import RunLogger
from src.tools import build_toolbox


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Lead-to-CRM autonomous agent")
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--linkedin", help="LinkedIn profile URL")
    group.add_argument("--text", help="Pasted profile text")
    group.add_argument("--file", help="Path to a file containing URL and/or text")
    return p


def main(argv: list[str] | None = None) -> int:
    load_dotenv()
    args = _build_parser().parse_args(argv)

    if args.file:
        lead = lead_parser.parse_file(args.file)
    elif args.linkedin:
        lead = lead_parser.parse(args.linkedin)
    else:
        lead = lead_parser.parse(args.text)

    print(f"[input] source={lead.source_type} url={lead.linkedin_url!r}")

    logger = RunLogger()
    print(f"[trace] {logger.path}")

    toolbox = build_toolbox()
    print(f"[tools] loaded {len(toolbox.anthropic_tools)} composio tools")

    summary = run(lead, toolbox, logger)
    print("\n[agent]", summary)
    print(f"\n[done] full execution trace -> {logger.path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
