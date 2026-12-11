"""Normalize author data and assemble reproducible primitive modules without importing them."""
import ast
import json
import re
from dataclasses import dataclass
from pprint import pformat

from .evolution_gate import EXPORTS, HOST_PRELUDE_CODE, parse_source, prepare_host_logic, validate_logic, words

MANIFEST_FIELDS = {"name", "summary", "visual_conventions", "prompt", "example_spec"}
_HOST_VALIDATOR = """def validate(ir, *, labels_required=False):
    c = ValidationCollector()
    if not c.add(isinstance(ir, dict), f"{NAME}: expected dict, got {type(ir).__name__}"):
        c.raise_if_any(NAME)
    c.check_choice(ir, NAME, "archetype", [NAME])
    c.raise_if_any(NAME)
    payload = {key: value for key, value in ir.items() if key != "archetype"}
    result = validate_payload(payload, labels_required=labels_required)
    check(isinstance(result, dict) and "archetype" not in result,
          "validate_payload must return a dict containing only payload fields")
    return result
"""
_HOST_VALIDATOR_AST = ast.dump(ast.parse(_HOST_VALIDATOR).body[0])


def _defines_payload_validator(nodes):
    return any(isinstance(node, ast.FunctionDef) and node.name == "validate_payload" for node in nodes)


@dataclass(frozen=True)
class PrimitiveManifest:
    name: str
    summary: str
    visual_conventions: str
    prompt: str
    example_spec: dict

    def exports(self, *, payload_validator=False):
        fields = self.example_spec.keys() - {"archetype"} if payload_validator else self.example_spec
        return dict(NAME=self.name, SUMMARY=self.summary, VISUAL_CONVENTIONS=self.visual_conventions,
                    PROMPT=self.prompt, EXAMPLE_SPEC=self.example_spec,
                    ALLOWED_FIELDS=tuple(sorted(fields)))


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


def assemble_primitive_module(manifest, logic_code, *, banned_topic_tokens=(), record_stripped=None):
    if isinstance(manifest, dict):
        manifest = normalize_manifest(manifest, banned_topic_tokens)
    tree, stripped = prepare_host_logic(logic_code, banned_topic_tokens)
    payload_validator = _defines_payload_validator(tree.body)
    exports = manifest.exports(payload_validator=payload_validator)
    constants = "\n".join(f"{key} = {pformat(value, sort_dicts=True)}" for key, value in exports.items())
    wrapper = f"{_HOST_VALIDATOR}\n" if payload_validator else ""
    source = f"{HOST_PRELUDE_CODE}\n{constants}\n\n{wrapper}{ast.unparse(tree)}\n"
    parse_source(source)
    if stripped and record_stripped is not None:
        record_stripped(stripped)
    return source


def read_primitive_metadata(source, banned_topic_tokens=()):
    """Read the unchanged on-disk export format of both current and older plugins."""
    tree = parse_source(source)
    metadata = {}
    has_prelude = source.startswith(HOST_PRELUDE_CODE)
    prelude_lines = HOST_PRELUDE_CODE.count("\n") if has_prelude else 0
    logic = []
    for node in tree.body:
        if node.lineno <= prelude_lines:
            continue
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
    payload_validator = _defines_payload_validator(logic)
    expected_fields = set(fields)
    if payload_validator:
        wrappers = [node for node in logic if isinstance(node, ast.FunctionDef) and node.name == "validate"]
        if not has_prelude or len(wrappers) != 1 or ast.dump(wrappers[0]) != _HOST_VALIDATOR_AST:
            raise ValueError("Expected exactly the host-generated validate wrapper")
        if "archetype" in expected_fields:
            raise ValueError("Payload fields cannot contain the host-owned archetype")
        expected_fields.add("archetype")
        logic.remove(wrappers[0])
    if not isinstance(example, dict) or example.get("archetype") != name or not example.keys() <= expected_fields:
        raise ValueError("Invalid EXAMPLE_SPEC archetype or fields")
    validate_logic(ast.Module(body=logic, type_ignores=[]), banned_topic_tokens, legacy_imports=not has_prelude)
    return metadata
