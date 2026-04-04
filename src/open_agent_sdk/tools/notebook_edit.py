"""
Notebook Edit Tool

Edit Jupyter notebook cells (.ipynb files).
Supports insert, replace, and delete operations.
"""

from __future__ import annotations

import json
import os

from pydantic import BaseModel, Field

from open_agent_sdk.tools.types import define_tool


def _source_to_lines(source: str) -> list[str]:
    """Split source text into a list of lines with \\n, matching .ipynb format."""
    lines = source.split("\n")
    return [line + "\n" if i < len(lines) - 1 else line for i, line in enumerate(lines)]


class NotebookEditInput(BaseModel):
    file_path: str = Field(description="Path to the .ipynb notebook file")
    command: str = Field(description="Operation: insert, replace, or delete")
    cell_number: int = Field(description="0-indexed cell position")
    cell_type: str = Field(default="code", description="Cell type: code, markdown, raw")
    source: str = Field(
        default="", description="Cell source content (required for insert and replace)"
    )


async def _notebook_edit_call(input_data: NotebookEditInput, context) -> str:
    file_path = input_data.file_path
    command = input_data.command
    cell_number = input_data.cell_number
    cell_type = input_data.cell_type
    source = input_data.source

    # Resolve path
    cwd = getattr(context, "cwd", None) or os.getcwd()
    abs_path = file_path if os.path.isabs(file_path) else os.path.join(cwd, file_path)

    if not os.path.exists(abs_path):
        return f"File not found: {file_path}"

    try:
        with open(abs_path, encoding="utf-8") as f:
            notebook = json.load(f)
    except json.JSONDecodeError as e:
        return f"Failed to parse notebook JSON: {e}"
    except OSError as e:
        return f"Failed to read file: {e}"

    cells: list = notebook.get("cells", [])

    if command == "insert":
        source_lines = _source_to_lines(source)
        new_cell: dict = {
            "cell_type": cell_type,
            "source": source_lines,
            "metadata": {},
        }
        if cell_type == "code":
            new_cell["outputs"] = []
            new_cell["execution_count"] = None

        idx = min(cell_number, len(cells))
        cells.insert(idx, new_cell)
        notebook["cells"] = cells

    elif command == "replace":
        if cell_number >= len(cells):
            return f"Cell index {cell_number} is out of range (notebook has {len(cells)} cells)."
        source_lines = _source_to_lines(source)
        cells[cell_number]["source"] = source_lines
        if cell_type:
            cells[cell_number]["cell_type"] = cell_type
        notebook["cells"] = cells

    elif command == "delete":
        if cell_number >= len(cells):
            return f"Cell index {cell_number} is out of range (notebook has {len(cells)} cells)."
        cells.pop(cell_number)
        notebook["cells"] = cells

    else:
        return f"Unknown command: {command}. Use insert, replace, or delete."

    try:
        with open(abs_path, "w", encoding="utf-8") as f:
            f.write(json.dumps(notebook, indent=1))
    except OSError as e:
        return f"Failed to write file: {e}"

    return f"Notebook {command} at cell {cell_number} succeeded."


NotebookEditTool = define_tool(
    name="NotebookEdit",
    description=(
        "Edit a Jupyter notebook (.ipynb) by inserting, replacing, or deleting cells. "
        "Cell numbers are 0-indexed."
    ),
    input_schema=NotebookEditInput,
    is_read_only=False,
    is_concurrency_safe=False,
    call=_notebook_edit_call,
)
