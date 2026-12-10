"""Normalize author data and assemble reproducible primitive modules without importing them."""
import ast
import json
import re
from dataclasses import dataclass
from pprint import pformat

from .evolution_gate import EXPORTS, parse_source, validate_logic, words

HEADER = """import math
import numpy as np
from biology_expert.ir_fields import ValidationCollector
from biology_expert.parametric_scene import Samples, check, compile_scene, fraction, identities, mask, windows
"""
MANIFEST_FIELDS = {"name", "summary", "visual_conventions", "prompt", "example_spec"}
SDK_BINDINGS = {"math", "np", "ValidationCollector", "Samples", "check", "compile_scene",
                "fraction", "identities", "mask", "windows"}


@dataclass(frozen=True)
class PrimitiveManifest:
    name: str
    summary: str
    visual_conventions: str
    prompt: str
    example_spec: dict

    def exports(self):
        return dict(NAME=self.name, SUMMARY=self.summary, VISUAL_CONVENTIONS=self.visual_conventions,
                    PROMPT=self.prompt, EXAMPLE_SPEC=self.example_spec,
                    ALLOWED_FIELDS=tuple(sorted(self.example_spec)))


def _text(value):
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, list):
        return "\n".join(filter(None, map(_text, value)))
    if isinstance(value, dict):
        return "; ".join(f"{key}: {text}" for key, item in sorted(value.items())
                         if (text := _text(item)))
    if type(value) in (bool, int, float):
        return str(value)
    return ""


def normalize_manifest(raw, banned_topic_tokens=(), registered_names=()):
    if not isinstance(raw, dict) or raw.keys() != MANIFEST_FIELDS:
        raise ValueError(f"manifest must contain {sorted(MANIFEST_FIELDS)}")
    name = raw["name"]
    if not isinstance(name, str) or not re.fullmatch(r"[a-z][a-z0-9_]{2,47}", name):
        raise ValueError("manifest.name must be a 3–48 character lower-case abstract identifier")
    if words(name) & set(banned_topic_tokens):
        raise ValueError(f"Topic-specific manifest.name: {name}")
    if name in registered_names:
        raise ValueError(f"Choose a new abstract plugin name: {name} is registered")
    text = {}
    for field in ("summary", "visual_conventions", "prompt"):
        value = raw[field]
        text[field] = _text(value)
        if not isinstance(value, (str, dict, list)) or not text[field]:
            raise ValueError(f"manifest.{field} must contain nonempty text")
    example = raw["example_spec"]
    if not isinstance(example, dict) or not example:
        raise ValueError("manifest.example_spec must be a nonempty JSON object")
    example = json.loads(json.dumps(example | {"archetype": name}, sort_keys=True, allow_nan=False))
    return PrimitiveManifest(name, **text, example_spec=example)


def _import_source(node):
    if isinstance(node, ast.Import):
        return None
    if node.level and node.module in ("ir_fields", "parametric_scene", "canvas_geometry"):
        return "biology_expert." + node.module
    return node.module


def _drop_fixed_imports(tree):
    standard = ast.parse(HEADER)
    fixed_modules = {(a.name, a.asname) for node in standard.body if isinstance(node, ast.Import)
                     for a in node.names}
    fixed_members = {(_import_source(node), a.name, a.asname)
                     for node in standard.body if isinstance(node, ast.ImportFrom) for a in node.names}
    for node in tree.body:
        if isinstance(node, ast.Import):
            node.names = [a for a in node.names if (a.name, a.asname) not in fixed_modules]
        elif isinstance(node, ast.ImportFrom):
            node.names = [a for a in node.names if (_import_source(node), a.name, a.asname) not in fixed_members]
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            if any((a.asname or a.name.split(".")[0]) in SDK_BINDINGS for a in node.names):
                raise ValueError("Logic cannot replace a fixed SDK import")
            if not node.names:
                continue
        if isinstance(node, ast.FunctionDef) and node.name in SDK_BINDINGS or isinstance(node, ast.Assign) and any(
                isinstance(target, ast.Name) and target.id in SDK_BINDINGS for target in node.targets):
            raise ValueError("Logic cannot replace a fixed SDK binding")
        yield node


def assemble_primitive_module(manifest, logic_code, *, banned_topic_tokens=()):
    if isinstance(manifest, dict):
        manifest = normalize_manifest(manifest, banned_topic_tokens)
    tree = parse_source(logic_code)
    validate_logic(tree, banned_topic_tokens)
    tree.body = list(_drop_fixed_imports(tree))
    constants = "\n".join(f"{key} = {pformat(value, sort_dicts=True)}" for key, value in manifest.exports().items())
    source = f"{HEADER}\n{constants}\n\n{ast.unparse(tree)}\n"
    parse_source(source)
    return source


def read_primitive_metadata(source, banned_topic_tokens=()):
    """Read the unchanged on-disk export format of both current and older plugins."""
    tree = parse_source(source)
    metadata = {}
    logic = []
    for node in tree.body:
        if not isinstance(node, ast.Assign) or not any(
                isinstance(target, ast.Name) and target.id in EXPORTS for target in node.targets):
            logic.append(node)
            continue
        if len(node.targets) != 1 or node.targets[0].id in metadata:
            raise ValueError("Use one assignment per exported constant")
        metadata[node.targets[0].id] = ast.literal_eval(node.value)
    if metadata.keys() != EXPORTS:
        raise ValueError("Missing plugin SDK exports")
    name = metadata["NAME"]
    if (not isinstance(name, str) or not re.fullmatch(r"[a-z][a-z0-9_]{2,63}", name)
            or words(name) & set(banned_topic_tokens)):
        raise ValueError("Invalid registered NAME")
    for field in ("SUMMARY", "PROMPT", "VISUAL_CONVENTIONS"):
        if not isinstance(metadata[field], str) or not metadata[field].strip():
            raise ValueError(f"{field} must be a nonempty string")
    fields, example = metadata["ALLOWED_FIELDS"], metadata["EXAMPLE_SPEC"]
    if not isinstance(fields, (list, tuple, set)) or not all(isinstance(field, str) for field in fields):
        raise ValueError("Invalid ALLOWED_FIELDS")
    if not isinstance(example, dict) or example.get("archetype") != name or not example.keys() <= set(fields):
        raise ValueError("Invalid EXAMPLE_SPEC archetype or fields")
    validate_logic(ast.Module(body=logic, type_ignores=[]), banned_topic_tokens)
    return metadata
