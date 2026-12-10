"""Static validation of untrusted primitive and test source."""
import ast
import re

SAFE = {"math", "typing", "dataclasses", "numpy", "PIL", "PIL.ImageDraw"}
SDK = {"ir_fields", "parametric_scene", "canvas_geometry"}
TEST_IMPORTS = {"pytest", "types", "biology_expert.overlay_composer", "biology_expert.scene_critic",
                "biology_expert.evolved_primitives", "biology_expert.evolved_primitives.candidate"}
DANGEROUS = {"eval", "exec", "compile", "__import__", "open", "getattr", "setattr", "delattr",
             "globals", "locals", "vars", "input", "breakpoint", "help", "print", "load", "save",
             "savez", "savez_compressed", "memmap", "fromfile", "tofile", "ctypeslib", "DataSource",
             "loadtxt", "genfromtxt", "fromregex", "dump", "dumps", "system", "f2py"}
EXPORTS = {"NAME", "SUMMARY", "VISUAL_CONVENTIONS", "PROMPT", "EXAMPLE_SPEC", "ALLOWED_FIELDS"}
FUNCTIONS = {"validate", "compile_ir", "draw_frame", "audit"}


def words(value):
    return set(re.findall(r"[a-z]+", re.sub(r"([a-z])([A-Z])", r"\1 \2", value).lower()))


def _import_allowed(module, relative, tests):
    if relative:
        return relative <= 2 and module in SDK
    return (module in SAFE or module in {"biology_expert." + name for name in SDK}
            or tests and module in TEST_IMPORTS)


def _calls(node):
    return {n.func.id if isinstance(n.func, ast.Name) else n.func.attr
            for n in ast.walk(node) if isinstance(n, ast.Call) and isinstance(n.func, (ast.Name, ast.Attribute))}


def ast_security_and_hygiene_gate(source, banned_topic_tokens=(), *, tests=False):
    if not isinstance(source, str) or len(source) > 65_536:
        raise ValueError("Expected source text within 64 KiB")
    tree = ast.parse(source)
    banned = set(banned_topic_tokens)
    functions = {}
    exports = {}
    for node in tree.body:
        if isinstance(node, ast.FunctionDef):
            functions[node.name] = node
            if node.decorator_list:
                raise ValueError(f"Top-level decorators are unsupported at line {node.lineno}")
        elif isinstance(node, ast.Assign) and all(isinstance(t, ast.Name) for t in node.targets):
            for target in node.targets:
                if target.id == "ALLOWED_FIELDS" and isinstance(node.value, (ast.Set, ast.List, ast.Tuple)):
                    value = [ast.literal_eval(x) for x in node.value.elts]
                else:
                    try:
                        value = ast.literal_eval(node.value)
                    except (ValueError, TypeError) as exc:
                        raise ValueError(f"Top-level {target.id} must be a literal") from exc
                exports[target.id] = value
        elif not (isinstance(node, (ast.Import, ast.ImportFrom))
                  or isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)
                  and isinstance(node.value.value, str)):
            raise ValueError(f"Unsupported module statement at line {node.lineno}")

    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            imports = [(a.name, 0) for a in node.names] if isinstance(node, ast.Import) else [(node.module or "", node.level)]
            for module, level in imports:
                if not _import_allowed(module, level, tests):
                    raise ValueError(f"Import denied at line {node.lineno}: {module}")
            if any(a.name == "*" or a.name in DANGEROUS or a.name.startswith("_") for a in node.names):
                raise ValueError(f"Unsafe import member at line {node.lineno}")
        identifier = (node.id if isinstance(node, ast.Name) else node.attr if isinstance(node, ast.Attribute)
                      else node.name if isinstance(node, (ast.FunctionDef, ast.ClassDef))
                      else node.arg if isinstance(node, ast.arg) else None)
        if identifier and (identifier.startswith("__") or identifier in DANGEROUS):
            raise ValueError(f"Unsafe name at line {node.lineno}: {identifier}")
        if banned and not tests:
            token_set = words(identifier) if identifier else words(node.value) if isinstance(node, ast.Constant) and isinstance(node.value, str) else set()
            if token_set & banned:
                raise ValueError(f"Topic-specific token at line {node.lineno}: {sorted(token_set & banned)}")
    if tests:
        cases = [n for name, n in functions.items() if name.startswith("test_")]
        if len(cases) < 3 or any(not any(isinstance(x, ast.Assert) for x in ast.walk(n)) for n in cases):
            raise ValueError("Provide at least three pytest functions with assertions")
        if not {"compile_ir", "render", "compose", "l0_check", "audit"} <= _calls(tree):
            raise ValueError("Self-tests must exercise compile/render/compose/L0 and video audit")
        return {}
    if not EXPORTS <= exports.keys() or not FUNCTIONS <= functions.keys():
        raise ValueError("Missing plugin SDK exports")
    name = exports["NAME"]
    if not isinstance(name, str) or not re.fullmatch(r"[a-z][a-z0-9_]{2,63}", name):
        raise ValueError("NAME must be a safe lower-case abstract identifier")
    fields = exports["ALLOWED_FIELDS"]
    example = exports["EXAMPLE_SPEC"]
    if not isinstance(fields,(list,tuple)) or not all(isinstance(key,str) for key in fields):
        raise ValueError("ALLOWED_FIELDS must be a literal list or tuple of field names")
    if not isinstance(example,dict):
        raise ValueError("EXAMPLE_SPEC must be a literal dictionary")
    if example.get("archetype") != name:
        raise ValueError(f"EXAMPLE_SPEC['archetype'] is {example.get('archetype')!r}; set it to NAME {name!r}")
    missing_fields = set(example) - set(fields)
    if missing_fields:
        raise ValueError(f"Add these EXAMPLE_SPEC keys to ALLOWED_FIELDS: {sorted(missing_fields)}")
    if not all(isinstance(exports[k],str) and exports[k].strip() for k in ("SUMMARY","PROMPT","VISUAL_CONVENTIONS")):
        raise ValueError("SUMMARY, PROMPT and VISUAL_CONVENTIONS must be nonempty strings")
    if "compile_scene" not in _calls(functions["compile_ir"]):
        raise ValueError("compile_ir must use compile_scene")
    audit = functions["audit"]
    if not {"Samples","frame","mask"} <= _calls(audit):
        raise ValueError("audit must decode video with Samples.frame and measure pixels with mask")
    if any(isinstance(n,ast.Return) and (
        isinstance(n.value,ast.Constant) and n.value.value is True
        or isinstance(n.value,ast.Dict) and any(isinstance(k,ast.Constant) and k.value=="passed"
            and isinstance(v,ast.Constant) and v.value is True for k,v in zip(n.value.keys,n.value.values)))
           for n in ast.walk(audit)):
        raise ValueError("audit cannot return a literal pass")
    return {key:exports[key] for key in EXPORTS}
