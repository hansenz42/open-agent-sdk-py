"""
LSP Tool

Language Server Protocol operations using ripgrep fallback for symbol search.
"""

from __future__ import annotations

import asyncio
import os
import re

from open_agent_sdk.tools.types import define_tool

_LSP_EXTENSIONS = "ts,tsx,js,jsx,py,java,go,rs,rb,cs,cpp,c,h,hpp,swift,kt,scala"


async def _get_symbol_at_position(
    file_path: str, line: int, character: int, cwd: str
) -> str | None:
    """Extract the symbol word at a given line/character in a file."""
    try:
        abs_path = (
            file_path if os.path.isabs(file_path) else os.path.join(cwd, file_path)
        )
        with open(abs_path, encoding="utf-8") as f:
            lines = f.readlines()
        if line >= len(lines):
            return None
        line_text = lines[line].rstrip("\n")
        matches = list(re.finditer(r"\b\w+\b", line_text))
        for m in matches:
            if m.start() <= character <= m.end():
                return m.group()
        return None
    except OSError:
        return None


async def _run_rg(args: list[str], timeout: float = 10.0) -> str:
    """Run ripgrep and return combined stdout."""
    try:
        proc = await asyncio.create_subprocess_exec(
            "rg",
            *args,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
        )
        stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=timeout)
        return stdout.decode("utf-8", errors="replace")
    except (asyncio.TimeoutError, FileNotFoundError, OSError):
        return ""


async def _lsp_call(input_data: dict, context) -> str:
    operation: str = input_data.get("operation", "")
    file_path: str = input_data.get("file_path", "")
    line: int = int(input_data.get("line", 0))
    character: int = int(input_data.get("character", 0))
    query: str = input_data.get("query", "")

    cwd = getattr(context, "cwd", None) or os.getcwd()

    if operation in ("goToDefinition", "goToImplementation"):
        if not file_path:
            return "file_path is required for goToDefinition/goToImplementation."
        symbol = await _get_symbol_at_position(file_path, line, character, cwd)
        if not symbol:
            return f"Could not find a symbol at line {line}, character {character}."
        pattern = (
            r"(?:function|class|interface|type|const|let|var|export\s+(?:default\s+)?"
            r"(?:function|class|interface|type|const|let|var|async\s+function))\s+"
            + re.escape(symbol)
        )
        output = await _run_rg(
            [
                "-n",
                pattern,
                cwd,
                "--type-add",
                f"src:{{{_LSP_EXTENSIONS}}}",
                "-t",
                "src",
            ]
        )
        if not output:
            return f'No definition found for "{symbol}".'
        return f'Definition for "{symbol}":\n{output.strip()}'

    elif operation == "findReferences":
        if not file_path:
            return "file_path is required for findReferences."
        symbol = await _get_symbol_at_position(file_path, line, character, cwd)
        if not symbol:
            return f"Could not find a symbol at line {line}, character {character}."
        output = await _run_rg(["-n", re.escape(symbol), cwd])
        lines_out = output.splitlines()[:50]
        if not lines_out:
            return f'No references found for "{symbol}".'
        return f'References for "{symbol}" ({len(lines_out)} results):\n' + "\n".join(
            lines_out
        )

    elif operation == "hover":
        return (
            "Hover requires a running language server. "
            "Use the Read tool to view the file and inspect the symbol manually."
        )

    elif operation == "documentSymbol":
        if not file_path:
            return "file_path is required for documentSymbol."
        abs_path = (
            file_path if os.path.isabs(file_path) else os.path.join(cwd, file_path)
        )
        pattern = (
            r"^\s*(?:export\s+)?(?:function|class|interface|type"
            r"|const|let|var|enum|def|async def)\s+\w+"
        )
        output = await _run_rg(["-n", pattern, abs_path])
        if not output:
            return f"No symbols found in {file_path}."
        return f"Symbols in {file_path}:\n{output.strip()}"

    elif operation == "workspaceSymbol":
        if not query:
            return "query is required for workspaceSymbol."
        output = await _run_rg(["-n", re.escape(query), cwd])
        lines_out = output.splitlines()[:30]
        if not lines_out:
            return f'No workspace symbols found for "{query}".'
        return f'Workspace symbols for "{query}":\n' + "\n".join(lines_out)

    elif operation in ("prepareCallHierarchy", "incomingCalls", "outgoingCalls"):
        return (
            f"{operation} requires a running language server. "
            "Use goToDefinition and findReferences to trace call relationships manually."
        )

    else:
        return f'Unknown LSP operation: "{operation}".'


LSPTool = define_tool(
    name="LSP",
    description=(
        "Language Server Protocol operations for code intelligence. "
        "Supports: goToDefinition, goToImplementation, findReferences, hover, "
        "documentSymbol, workspaceSymbol, prepareCallHierarchy, incomingCalls, outgoingCalls."
    ),
    input_schema={
        "properties": {
            "operation": {
                "type": "string",
                "enum": [
                    "goToDefinition",
                    "goToImplementation",
                    "findReferences",
                    "hover",
                    "documentSymbol",
                    "workspaceSymbol",
                    "prepareCallHierarchy",
                    "incomingCalls",
                    "outgoingCalls",
                ],
                "description": "LSP operation to perform",
            },
            "file_path": {
                "type": "string",
                "description": "Path to the source file",
            },
            "line": {
                "type": "number",
                "description": "0-indexed line number in the file",
            },
            "character": {
                "type": "number",
                "description": "0-indexed character offset in the line",
            },
            "query": {
                "type": "string",
                "description": "Symbol query (for workspaceSymbol)",
            },
        },
        "required": ["operation"],
    },
    is_read_only=True,
    is_concurrency_safe=True,
    call=_lsp_call,
)
