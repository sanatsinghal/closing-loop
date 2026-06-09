"""Claude tool-use loop for the lead-to-CRM agent.

We drive the loop manually rather than using Composio's bundled
`handle_tool_calls` helper so that every step lands in our JSONL
execution log — that log is one of the hackathon deliverables.
"""

from __future__ import annotations

import os
from typing import Any

from anthropic import Anthropic

from .lead_parser import LeadInput
from .logger import RunLogger
from .prompts import USER_TEMPLATE, system_prompt
from .tools import ToolBox

MAX_TURNS = 12  # plenty of headroom for 4 tool calls + retries


def run(lead: LeadInput, toolbox: ToolBox, logger: RunLogger) -> str:
    anthropic = Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    model = os.environ.get("ANTHROPIC_MODEL", "claude-opus-4-7")
    slack_channel = os.environ["SLACK_CHANNEL_ID"]
    demo_email = os.environ.get("DEMO_EMAIL_OVERRIDE") or None

    sys = system_prompt(slack_channel, demo_email)
    user = USER_TEMPLATE.format(lead_block=lead.to_prompt_block())

    logger.llm_turn("system", {"prompt_chars": len(sys)})
    logger.llm_turn("user", user)

    messages: list[dict[str, Any]] = [{"role": "user", "content": user}]

    final_text = ""
    for turn in range(MAX_TURNS):
        response = anthropic.messages.create(
            model=model,
            max_tokens=2048,
            system=sys,
            tools=toolbox.anthropic_tools,
            messages=messages,
        )

        # record the assistant turn
        assistant_blocks: list[dict[str, Any]] = []
        for block in response.content:
            assistant_blocks.append(block.model_dump())
        logger.llm_turn(
            "assistant",
            {"stop_reason": response.stop_reason, "blocks": assistant_blocks},
        )
        messages.append({"role": "assistant", "content": assistant_blocks})

        if response.stop_reason != "tool_use":
            # final answer — pull text and exit
            for block in response.content:
                if block.type == "text":
                    final_text = block.text
            break

        # execute every tool_use block in this turn, append results
        tool_results: list[dict[str, Any]] = []
        for block in response.content:
            if block.type != "tool_use":
                continue
            result = toolbox.execute(block.name, block.input, logger)
            tool_results.append(
                {
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": _shrink_result(result),
                    "is_error": not bool(
                        result.get("successful", result.get("successfull", True))
                    ),
                }
            )
        messages.append({"role": "user", "content": tool_results})
    else:
        final_text = "(max turns exhausted without a final response)"

    logger.finish(final_text)
    return final_text


def _shrink_result(result: dict[str, Any]) -> str:
    """Trim huge API responses before feeding them back to Claude.

    Composio responses often include the entire upstream payload; the
    model only needs the success flag plus a few identifying fields.
    """
    import json

    keep = {
        "successful",
        "successfull",
        "error",
        "data",
    }
    trimmed = {k: v for k, v in result.items() if k in keep}
    text = json.dumps(trimmed, default=str)
    if len(text) > 4000:
        text = text[:4000] + "...[truncated]"
    return text
