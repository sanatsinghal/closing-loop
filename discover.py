"""List the actual tool slugs available in your Composio account for a given toolkit.

Usage:
    python discover.py SLACK
    python discover.py HUBSPOT
    python discover.py GMAIL

Use this when a slug in src/tools.py TOOL_SLUGS isn't recognized. Composio
periodically renames or restructures tools; this script prints the current
canonical names so you know what to put in TOOL_SLUGS.
"""

from __future__ import annotations

import os
import sys

from composio import Composio
from dotenv import load_dotenv


def main(toolkit: str) -> int:
    load_dotenv()
    api_key = os.environ.get("COMPOSIO_API_KEY")
    if not api_key:
        print("COMPOSIO_API_KEY missing in .env", file=sys.stderr)
        return 1
    user_id = os.environ.get("COMPOSIO_USER_ID", "default")

    # Default provider (no AnthropicProvider) so we get the raw tool list,
    # not Anthropic-formatted dicts.
    composio = Composio(api_key=api_key, dangerously_skip_version_check=True)

    tools = composio.tools.get(
        user_id=user_id,
        toolkits=[toolkit.upper()],
        limit=200,
    )

    print(f"\n=== {toolkit.upper()} — {len(tools)} tools available ===\n")
    for t in tools:
        # Tool objects may be dicts or pydantic models depending on SDK version
        if isinstance(t, dict):
            name = t.get("function", {}).get("name") or t.get("name") or t.get("slug")
            desc = (
                t.get("function", {}).get("description")
                or t.get("description")
                or ""
            )
        else:
            name = getattr(t, "name", None) or getattr(t, "slug", str(t))
            desc = getattr(t, "description", "") or ""

        desc_short = (desc[:80] + "...") if len(desc) > 80 else desc
        print(f"  {name}")
        if desc_short:
            print(f"      {desc_short}")
    print()
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python discover.py <TOOLKIT>")
        print("Example: python discover.py SLACK")
        sys.exit(1)
    sys.exit(main(sys.argv[1]))
