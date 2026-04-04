"""
Notebook Edit Tool

Edit Jupyter notebook cells (.ipynb files).
Supports insert, replace, and delete operations.
"""

from __future__ import annotations

import json
import os

from open_agent_sdk.tools.types import define_tool


def _source_to_lines(source: str) -> list[str]:
    """Split source text into a list of lines with \\n, matching .ipynb format."""
    lines = source.split("\n")
    return [line + "\n" if i < len(lines) - 1 else line for i, line in enumerate(lines)]


async def _notebook_edit_call(input_data: dict, context) -> str:
    file_path: str = input_data.get("file_path", "")
    command: str = input_data.get("command", "")
    cell_number: int = int(input_data.get("cell_number", 0))
    cell_type: str = input_data.get("cell_type", "code")
    source: str = input_data.get("source", "")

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
    input_schema={
        "properties": {
            "file_path": {
                "type": "string",
                "description": "Path to the .ipynb notebook file",
            },
            "command": {
                "type": "string",
                "enum": ["insert", "replace", "delete"],
                "description": (
                    "Operation: insert a new cell, replace an existing cell,"
                    " or delete a cell"
                ),
            },
            "cell_number": {
                "type": "number",
                "description": (
                    "0-indexed cell position (insert: position to insert at;"
                    " replace/delete: cell to modify)"
                ),
            },
            "cell_type": {
                "type": "string",
                "enum": ["code", "markdown", "raw"],
                "description": "Cell type (default: code)",
            },
            "source": {
                "type": "string",
                "description": "Cell source content (required for insert and replace)",
            },
        },
        "required": ["file_path", "command", "cell_number"],
    },
    is_read_only=False,
    is_concurrency_safe=False,
    call=_notebook_edit_call,
)
