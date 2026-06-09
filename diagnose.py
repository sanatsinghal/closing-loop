"""Diagnose Composio setup without running the full agent.

Prints:
  - Discovered version of each toolkit
  - The slugs we'll feed Claude
  - A single test execute() call to confirm versioning works end-to-end

Usage:
    python diagnose.py
"""

from __future__ import annotations

import os
import sys

from dotenv import load_dotenv

from src.tools import (
    TOOL_SLUGS,
    _discover_toolkit_version,
    _toolkit_for,
    build_toolbox,
)
from src.logger import RunLogger


def main() -> int:
    load_dotenv()

    print("=== composio configuration diagnosis ===\n")

    try:
        toolbox = build_toolbox()
    except Exception as exc:  # noqa: BLE001
        print(f"[FATAL] build_toolbox failed: {exc}")
        return 1

    print(f"\nTOOL_SLUGS:                {TOOL_SLUGS}")
    print(f"anthropic_tools returned:  {len(toolbox.anthropic_tools)}")
    print(f"toolkit_versions:          {toolbox.toolkit_versions}")
    print(
        "env COMPOSIO_TOOLKIT_VERSION_*: "
        + ", ".join(
            f"{k}={v}"
            for k, v in os.environ.items()
            if k.startswith("COMPOSIO_TOOLKIT_VERSION_")
        )
    )

    if len(toolbox.anthropic_tools) != len(TOOL_SLUGS):
        print(
            "\n[WARN] Fewer tools came back than requested — at least one slug is "
            "wrong. Run `python discover.py <TOOLKIT>` for each toolkit."
        )
        return 1

    # Lightweight live test: Slack send_message to your channel.
    channel = os.environ.get("SLACK_CHANNEL_ID")
    if not channel:
        print("\n[skip] no SLACK_CHANNEL_ID set; not running live test")
        return 0

    logger = RunLogger()
    print(f"\n[live-test] firing SLACK_SEND_MESSAGE -> {channel}")
    print(f"[live-test] trace -> {logger.path}")
    result = toolbox.execute(
        "SLACK_SEND_MESSAGE",
        {
            "channel": channel,
            "markdown_text": ":white_check_mark: diagnose.py — Composio version wiring works.",
        },
        logger,
    )
    ok = result.get("successful", result.get("successfull", False))
    print(f"[live-test] ok={ok}")
    if not ok:
        print(f"[live-test] result={result}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
