"""
AskUserQuestionTool - Interactive user questions.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable

from open_agent_sdk.tools.types import define_tool

# Callback for handling user questions
_question_handler: Callable[[str, list[str] | None], Awaitable[str]] | None = None


def set_question_handler(
    handler: Callable[[str, list[str] | None], Awaitable[str]],
) -> None:
    global _question_handler
    _question_handler = handler


def clear_question_handler() -> None:
    global _question_handler
    _question_handler = None


async def _ask_user_call(input_data: dict, context) -> str | dict:
    question = input_data.get("question", "")
    options = input_data.get("options")

    if _question_handler is not None:
        try:
            answer = await _question_handler(question, options)
            return answer
        except Exception as e:
            return {"data": f"User declined to answer: {e}", "is_error": True}

    # Non-interactive mode
    opts_str = f"\nOptions: {', '.join(options)}" if options else ""
    return (
        f"[Non-interactive mode] Question: {question}{opts_str}\n\n"
        "No user available to answer. Proceeding with best judgment."
    )


AskUserQuestionTool = define_tool(
    name="AskUserQuestion",
    description=(
        "Ask the user a question and wait for their response. "
        "Use when you need clarification or input from the user."
    ),
    input_schema={
        "properties": {
            "question": {
                "type": "string",
                "description": "The question to ask the user",
            },
            "options": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Optional list of choices for the user",
            },
            "allow_multiselect": {
                "type": "boolean",
                "description": "Allow the user to select multiple options",
            },
        },
        "required": ["question"],
    },
    is_read_only=True,
    is_concurrency_safe=False,
    call=_ask_user_call,
)
