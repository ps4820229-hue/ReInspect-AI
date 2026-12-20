#!/usr/bin/env python3
"""Verify the submission checkpoint's existing API/publisher/authentication files."""
import ast
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]


def check(root=ROOT):
    manifest = json.loads((root / 'shared/CONTRACT_FREEZE.json').read_text())
    failures = []
    for name, expected in manifest['files'].items():
        path = root / name
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            failures.append(name)
    source = (root / 'backend/app/main.py').read_text()
    definitions = {node.name: node for node in ast.parse(source).body
                   if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))}
    for name, expected in manifest['authentication_definitions'].items():
        node = definitions.get(name)
        actual = hashlib.sha256(ast.get_source_segment(source, node).encode()).hexdigest() if node else None
        if actual != expected:
            failures.append('backend/app/main.py:' + name)
    return {'checkpoint': manifest['checkpoint'], 'valid': not failures,
            'frozen_files': len(manifest['files']),
            'authentication_definitions': len(manifest['authentication_definitions']),
            'changed': failures}


if __name__ == '__main__':
    result = check()
    print(json.dumps(result, indent=2))
    sys.exit(0 if result['valid'] else 1)
