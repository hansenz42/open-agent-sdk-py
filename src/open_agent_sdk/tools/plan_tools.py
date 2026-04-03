"""
Plan Mode Tools

EnterPlanMode / ExitPlanMode - Structured planning workflow.
Allows the agent to enter a design/planning phase before execution.
"""

from __future__ import annotations

from open_agent_sdk.tools.types import define_tool

_plan_mode_active = False
_current_plan: str | None = None


def is_plan_mode_active() -> bool:
    return _plan_mode_active


def get_current_plan() -> str | None:
    return _current_plan


async def _enter_plan_mode_call(input_data: dict, context) -> str:
    global _plan_mode_active, _current_plan

    if _plan_mode_active:
        return "Already in plan mode."

    _plan_mode_active = True
    _current_plan = None
    return (
        "Entered plan mode. Design your approach before executing. "
        "Use ExitPlanMode when the plan is ready."
    )


async def _exit_plan_mode_call(input_data: dict, context) -> str:
    global _plan_mode_active, _current_plan

    if not _plan_mode_active:
        return "Not in plan mode."

    _plan_mode_active = False
    _current_plan = input_data.get("plan") or None

    approved = input_data.get("approved", True)
    status = "approved" if approved is not False else "pending approval"

    plan_text = f"\n\nPlan:\n{_current_plan}" if _current_plan else ""
    return f"Plan mode exited. Plan status: {status}.{plan_text}"


EnterPlanModeTool = define_tool(
    name="EnterPlanMode",
    description=(
        "Enter plan/design mode for complex tasks. "
        "In plan mode, the agent focuses on designing the approach before executing."
    ),
    input_schema={"properties": {}},
    is_read_only=False,
    is_concurrency_safe=False,
    call=_enter_plan_mode_call,
)

ExitPlanModeTool = define_tool(
    name="ExitPlanMode",
    description=(
        "Exit plan mode with a completed plan. "
        "The plan will be recorded and execution can proceed."
    ),
    input_schema={
        "properties": {
            "plan": {"type": "string", "description": "The completed plan"},
            "approved": {
                "type": "boolean",
                "description": "Whether the plan is approved for execution",
            },
        },
    },
    is_read_only=False,
    is_concurrency_safe=False,
    call=_exit_plan_mode_call,
)
