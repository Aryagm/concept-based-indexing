"""LLM judge for scoring code task solutions via Claude Code SDK."""

from __future__ import annotations

import re
from dataclasses import dataclass

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ClaudeSDKClient,
    ResultMessage,
)
from claude_agent_sdk.types import TextBlock

from config import CodeTask


@dataclass
class JudgeResult:
    score: float           # 0.0–1.0 composite (weighted)
    breakdown: dict        # {correctness, completeness, code_quality}
    reasoning: str
    input_tokens: int
    output_tokens: int
    cost_usd: float


# Scoring weights
WEIGHT_CORRECTNESS = 0.4
WEIGHT_COMPLETENESS = 0.3
WEIGHT_CODE_QUALITY = 0.3

# Model for judging
JUDGE_MODEL = "claude-opus-4-6"


def _build_judge_prompt(
    task: CodeTask,
    agent_diff: str,
    verification_passed: bool,
    verification_output: str,
) -> str:
    prompt = f"""You are an expert code reviewer scoring an AI agent's solution to a coding task.

## Task Description
{task.text}

## Task Type
{task.type}

## Agent's Diff
```diff
{agent_diff if agent_diff.strip() else "(no changes made)"}
```

## Verification Result
- **Passed**: {"Yes" if verification_passed else "No"}
- **Output**:
```
{verification_output[:2000] if verification_output else "(no output)"}
```
"""

    if task.scoring_rubric:
        prompt += f"""
## Scoring Rubric
{task.scoring_rubric}
"""

    if task.golden_diff:
        prompt += f"""
## Reference Solution (for comparison)
```diff
{task.golden_diff}
```
"""

    prompt += """
## Instructions

Score the solution on three dimensions, each from 0.0 to 1.0:

1. **CORRECTNESS** (weight 0.4): Does the change solve the task? Does verification pass? Are there bugs?
2. **COMPLETENESS** (weight 0.3): Edge cases handled? Thorough solution? Nothing missing?
3. **CODE_QUALITY** (weight 0.3): Clean, idiomatic, well-integrated with existing code?

Respond in EXACTLY this format (no other text before these lines):
CORRECTNESS: <0.0-1.0>
COMPLETENESS: <0.0-1.0>
CODE_QUALITY: <0.0-1.0>
REASONING: <your explanation>
"""
    return prompt


def _parse_judge_response(text: str) -> tuple[dict, str]:
    """Parse judge response into breakdown dict and reasoning."""
    breakdown = {"correctness": 0.0, "completeness": 0.0, "code_quality": 0.0}

    for key in ["CORRECTNESS", "COMPLETENESS", "CODE_QUALITY"]:
        match = re.search(rf"{key}:\s*([\d.]+)", text)
        if match:
            val = float(match.group(1))
            breakdown[key.lower()] = max(0.0, min(1.0, val))

    reasoning_match = re.search(r"REASONING:\s*(.+)", text, re.DOTALL)
    reasoning = reasoning_match.group(1).strip() if reasoning_match else text

    return breakdown, reasoning


async def judge_solution(
    task: CodeTask,
    agent_diff: str,
    verification_passed: bool,
    verification_output: str,
) -> JudgeResult:
    """Score a code task solution using an LLM judge.

    Uses ClaudeSDKClient (same auth as the rest of the framework — no
    separate ANTHROPIC_API_KEY needed).
    """
    options = ClaudeAgentOptions(
        model=JUDGE_MODEL,
        max_turns=1,
        permission_mode="bypassPermissions",
        allowed_tools=[],  # no tools — pure text response
    )

    prompt = _build_judge_prompt(task, agent_diff, verification_passed, verification_output)
    accumulated_text: list[str] = []
    input_tokens = 0
    output_tokens = 0
    cost = 0.0

    async with ClaudeSDKClient(options=options) as client:
        await client.query(prompt)

        async for msg in client.receive_response():
            if isinstance(msg, AssistantMessage):
                for block in msg.content:
                    if isinstance(block, TextBlock):
                        accumulated_text.append(block.text)

            elif isinstance(msg, ResultMessage):
                cost = msg.total_cost_usd or 0.0
                usage = msg.usage or {}
                input_tokens = usage.get("input_tokens", 0)
                output_tokens = usage.get("output_tokens", 0)

    text = "\n".join(accumulated_text)
    breakdown, reasoning = _parse_judge_response(text)

    composite = (
        WEIGHT_CORRECTNESS * breakdown["correctness"]
        + WEIGHT_COMPLETENESS * breakdown["completeness"]
        + WEIGHT_CODE_QUALITY * breakdown["code_quality"]
    )

    return JudgeResult(
        score=round(composite, 4),
        breakdown=breakdown,
        reasoning=reasoning,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        cost_usd=cost,
    )
