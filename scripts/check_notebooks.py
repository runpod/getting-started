"""Validate committed notebooks and optionally execute every local path without cloud access."""

import argparse
import ast
import re
import sys
from pathlib import Path
from urllib.parse import unquote

import nbformat
from jupyter_client import KernelManager
from nbclient import NotebookClient

ROOT = Path(__file__).resolve().parents[1]
OFFLINE_GUARD = """
import os
import socket

os.environ['PYTHON_DOTENV_DISABLED'] = '1'
os.environ['OTEL_SDK_DISABLED'] = 'true'
for name in list(os.environ):
    if name.startswith('RUNPOD_'):
        del os.environ[name]

_original_connect = socket.socket.connect
_original_getaddrinfo = socket.getaddrinfo
_loopback = {'127.0.0.1', '::1', 'localhost'}

def _offline_connect(sock, address):
    if not isinstance(address, tuple) or address[0] not in _loopback:
        raise RuntimeError('Offline notebook attempted a network connection')
    return _original_connect(sock, address)

def _offline_getaddrinfo(host, *args, **kwargs):
    if host not in _loopback:
        raise RuntimeError('Offline notebook attempted DNS lookup')
    return _original_getaddrinfo(host, *args, **kwargs)

socket.socket.connect = _offline_connect
socket.getaddrinfo = _offline_getaddrinfo

import requests
def _offline_request(*args, **kwargs):
    raise RuntimeError('Offline notebook attempted an HTTP request')
requests.Session.request = _offline_request

# Keep validation independent of any account already logged in on this machine.
import tempfile
from pathlib import Path
from runpod.cli.groups.config import functions as _runpod_credentials
_credential_directory = tempfile.TemporaryDirectory()
_runpod_credentials.CREDENTIAL_FILE = str(Path(_credential_directory.name) / 'config.toml')
"""


def check_links(source, parent):
    for target in re.findall(r"\[[^\]]*\]\(([^)]+)\)", source):
        if target.startswith(("https://", "http://", "mailto:", "#")):
            continue
        target = unquote(target.split("#", 1)[0])
        if not (parent / target).exists():
            raise ValueError(f"Broken local link in {parent}: {target}")


def check(path, execute, allow_saved_outputs=False):
    notebook = nbformat.read(path, as_version=4)
    nbformat.validate(notebook)
    gates_found = set()
    for index, cell in enumerate(notebook.cells):
        if re.search(r"https?://(?:rest\.runpod\.io\b|api\.runpod\.(?:io|ai)/v1\b)", cell.source):
            raise ValueError(f"{path}: use REST v2 URLs in notebook examples")
        if cell.cell_type == "code":
            if not allow_saved_outputs and (cell.outputs or cell.execution_count is not None):
                raise ValueError(f"{path}: cell {index} contains saved outputs or execution counts")
            tree = ast.parse(cell.source, filename=f"{path}:cell-{index}")
            for node in tree.body:
                if isinstance(node, ast.Assign):
                    for target in node.targets:
                        if isinstance(target, ast.Name) and target.id in {
                            "LIVE",
                            "ALLOW_MUTATIONS",
                            "INSTALL_DEPENDENCIES",
                            "SAVE_API_KEY",
                            "CALL_HTTP",
                        }:
                            if (
                                not isinstance(node.value, ast.Constant)
                                or node.value.value is not False
                            ):
                                raise ValueError(f"{path}: {target.id} must default to False")
                            gates_found.add(target.id)
        elif cell.cell_type == "markdown":
            check_links(cell.source, path.parent)
    terminal_workflow = notebook.metadata.get("runpod_starter", {}).get("execution") == "terminal"
    if not terminal_workflow and not {"LIVE", "ALLOW_MUTATIONS"} <= gates_found:
        raise ValueError(f"{path}: missing explicit cloud-call defaults")
    if execute:
        notebook.cells.insert(0, nbformat.v4.new_code_cell(OFFLINE_GUARD))
        manager = KernelManager(kernel_name="python3")
        # Run the same interpreter as this validator, regardless of global kernel registrations.
        manager.kernel_spec.argv = [
            sys.executable,
            "-m",
            "ipykernel_launcher",
            "-f",
            "{connection_file}",
        ]
        NotebookClient(
            notebook,
            km=manager,
            timeout=60,
            resources={"metadata": {"path": str(path.parent)}},
        ).execute(cleanup_kc=True)
    print(f"{'EXECUTED' if execute else 'VALIDATED'} {path.relative_to(ROOT)}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--execute", action="store_true", help="Execute with cloud network calls blocked"
    )
    parser.add_argument(
        "--allow-saved-outputs",
        action="store_true",
        help="Validate working notebooks without deleting your saved results; CI stays strict",
    )
    args = parser.parse_args()
    paths = sorted(
        path
        for path in (ROOT / "notebooks").rglob("*.ipynb")
        if ".ipynb_checkpoints" not in path.parts
    )
    if not paths:
        raise ValueError("No notebooks found")
    for path in paths:
        check(path, args.execute, args.allow_saved_outputs)
    for path in ROOT.rglob("*.md"):
        if any(
            part in {".venv", ".git", ".ipynb_checkpoints"} for part in path.relative_to(ROOT).parts
        ):
            continue
        check_links(path.read_text(encoding="utf-8"), path.parent)
    print(f"Passed: {len(paths)} notebooks and repository Markdown links.")


if __name__ == "__main__":
    main()
