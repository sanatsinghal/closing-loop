"""Composio tool wiring.

We pull a small, curated set of tools (not the entire toolkit) so the
context window stays lean and the agent doesn't have to guess between
50 near-duplicate actions.

Composio's manual-execute path strictly requires explicit toolkit
versions ("latest" is rejected). We discover the current version of
each toolkit at startup and pass it explicitly on every execute() call.
"""

from __future__ import annotations

import os
import time
from dataclasses import dataclass, field
from typing import Any

from composio import Composio
from composio_anthropic import AnthropicProvider

from .logger import RunLogger


TOOL_SLUGS: list[str] = [
    "HUBSPOT_CREATE_CONTACT",
    "HUBSPOT_CREATE_COMPANY",
    "GMAIL_SEND_EMAIL",
    "SLACK_SEND_MESSAGE",
]

# Map each tool slug to its parent toolkit (the prefix before the first _).
def _toolkit_for(slug: str) -> str:
    return slug.split("_", 1)[0].upper()


@dataclass
class ToolBox:
    composio: Composio
    user_id: str
    anthropic_tools: list[dict[str, Any]]
    toolkit_versions: dict[str, str] = field(default_factory=dict)

    def execute(
        self,
        slug: str,
        arguments: dict[str, Any],
        logger: RunLogger,
    ) -> dict[str, Any]:
        """Run a single Composio tool call with explicit version, log it."""
        call_step = logger.tool_call(slug, arguments)
        started = time.perf_counter()
        toolkit = _toolkit_for(slug)
        version = self.toolkit_versions.get(toolkit)

        try:
            # Prefer per-call version kwarg; fall back gracefully if the
            # installed SDK doesn't accept it (constructor-level config
            # would still apply).
            try:
                result = self.composio.tools.execute(
                    slug=slug,
                    arguments=arguments,
                    user_id=self.user_id,
                    version=version,
                )
            except TypeError:
                result = self.composio.tools.execute(
                    slug=slug,
                    arguments=arguments,
                    user_id=self.user_id,
                )
            latency_ms = (time.perf_counter() - started) * 1000
            ok = bool(result.get("successful", result.get("successfull", True)))
            logger.tool_result(slug, ok, result, latency_ms, call_step)
            return result
        except Exception as exc:  # noqa: BLE001 — surface to LLM
            latency_ms = (time.perf_counter() - started) * 1000
            err = {"error": type(exc).__name__, "message": str(exc)}
            logger.tool_result(slug, False, err, latency_ms, call_step)
            return {"successful": False, "error": err}


def _discover_toolkit_version(composio: Composio, toolkit_slug: str) -> str | None:
    """Best-effort lookup of the current/latest version string for a toolkit.

    Composio's Python SDK has shifted toolkit-metadata shape across
    releases; we probe several attribute paths and return the first hit.
    """
    candidates: list[str] = []

    # Try a few call shapes
    tk = None
    try:
        tk = composio.toolkits.retrieve(slug=toolkit_slug.lower())
    except Exception:
        try:
            tk = composio.toolkits.retrieve(toolkit_slug.lower())
        except Exception:
            try:
                tk = composio.toolkits.get(toolkit_slug.lower())
            except Exception:
                return None

    if tk is None:
        return None

    # Drain candidate attributes (object form)
    for attr in (
        "current_version",
        "latest_version",
        "version",
        "default_version",
    ):
        v = getattr(tk, attr, None)
        if v:
            candidates.append(str(v))

    # Drain candidate keys (dict form)
    if isinstance(tk, dict):
        for k in ("current_version", "latest_version", "version", "default_version"):
            if tk.get(k):
                candidates.append(str(tk[k]))

    # Nested under .meta or similar
    meta = getattr(tk, "meta", None)
    if meta is not None:
        for attr in ("current_version", "latest_version", "version"):
            v = getattr(meta, attr, None)
            if v:
                candidates.append(str(v))

    return candidates[0] if candidates else None


def build_toolbox() -> ToolBox:
    api_key = os.environ.get("COMPOSIO_API_KEY")
    if not api_key:
        raise RuntimeError("COMPOSIO_API_KEY is not set")
    user_id = os.environ.get("COMPOSIO_USER_ID", "default")

    # First client: used for version discovery (no provider override needed).
    discovery = Composio(api_key=api_key)

    toolkits_needed = sorted({_toolkit_for(s) for s in TOOL_SLUGS})
    toolkit_versions: dict[str, str] = {}
    for tk in toolkits_needed:
        v = _discover_toolkit_version(discovery, tk)
        if v:
            toolkit_versions[tk] = v
            # Belt-and-suspenders: option 3 from Composio's error message
            # is to set env vars, which the SDK reads on its own paths.
            os.environ.setdefault(f"COMPOSIO_TOOLKIT_VERSION_{tk}", v)
            print(f"[versions] {tk} -> {v}")
        else:
            print(f"[versions] {tk} -> UNKNOWN (will rely on env / constructor default)")

    # Second client: configured with discovered versions + Anthropic tool schema.
    try:
        composio = Composio(
            api_key=api_key,
            provider=AnthropicProvider(),
            toolkit_versions=toolkit_versions or None,
        )
    except TypeError:
        # Older SDKs may not accept toolkit_versions on the constructor;
        # the per-call version kwarg in execute() still covers us.
        composio = Composio(api_key=api_key, provider=AnthropicProvider())

    anthropic_tools = composio.tools.get(user_id=user_id, tools=TOOL_SLUGS)
    return ToolBox(
        composio=composio,
        user_id=user_id,
        anthropic_tools=anthropic_tools,
        toolkit_versions=toolkit_versions,
    )
