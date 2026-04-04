"""
Plan Mode Tools

EnterPlanMode / ExitPlanMode - Structured planning workflow.
Allows the agent to enter a design/planning phase before execution.
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from open_agent_sdk.tools.types import define_tool

_plan_mode_active = False
_current_plan: str | None = None


def is_plan_mode_active() -> bool:
    return _plan_mode_active


def get_current_plan() -> str | None:
    return _current_plan


class EnterPlanModeInput(BaseModel):
    pass


class ExitPlanModeInput(BaseModel):
    plan: str | None = Field(default=None, description="The completed plan")
    approved: bool = Field(
        default=True, description="Whether the plan is approved for execution"
    )


async def _enter_plan_mode_call(input_data: EnterPlanModeInput, context) -> str:
    global _plan_mode_active, _current_plan

    if _plan_mode_active:
        return "Already in plan mode."

    _plan_mode_active = True
    _current_plan = None
    return (
        "Entered plan mode. Design your approach before executing. "
        "Use ExitPlanMode when the plan is ready."
    )


async def _exit_plan_mode_call(input_data: ExitPlanModeInput, context) -> str:
    global _plan_mode_active, _current_plan

    if not _plan_mode_active:
        return "Not in plan mode."

    _plan_mode_active = False
    _current_plan = input_data.plan

    status = "approved" if input_data.approved else "pending approval"
    plan_text = f"\n\nPlan:\n{_current_plan}" if _current_plan else ""
    return f"Plan mode exited. Plan status: {status}.{plan_text}"


EnterPlanModeTool = define_tool(
    name="EnterPlanMode",
    description=(
        "Enter plan/design mode for complex tasks. "
        "In plan mode, the agent focuses on designing the approach before executing."
    ),
    input_schema=EnterPlanModeInput,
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
    input_schema=ExitPlanModeInput,
    is_read_only=False,
    is_concurrency_safe=False,
    call=_exit_plan_mode_call,
)
