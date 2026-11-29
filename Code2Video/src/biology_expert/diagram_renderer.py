"""Restricted Manim diagrams with a low-resolution probe in the existing sandbox."""
import ast
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from .code2video_adapter import probe
from .scene_plan import DIAGRAM_CLARITY

SHAPES = set("""Circle Dot Ellipse Line DashedLine Polygon Rectangle RoundedRectangle Square
Arc Arrow DoubleArrow Annulus Triangle VMobject VGroup Group NumberLine Axes
SurroundingRectangle""".split())
ANIMATIONS = set("""Create Uncreate FadeIn FadeOut GrowFromCenter GrowArrow Transform
ReplacementTransform TransformFromCopy MoveAlongPath Indicate AnimationGroup LaggedStart""".split())
MATH = {"sqrt", "sin", "cos", "tan", "asin", "acos", "atan2", "hypot", "pi"}
BUILTINS = {"range", "abs", "min", "max", "round", "len", "enumerate", "zip", "sum",
            "list", "tuple", "dict", "set"}
NUMPY = {"array", "linspace", "sin", "cos", "sqrt", "clip", "pi", "arctan2"}
CONTAINER_METHODS = {"append", "extend", "pop", "insert", "clear", "copy", "keys",
                     "values", "items", "get", "format", "join", "strip", "lower", "upper"}
FUNCTIONS = SHAPES | ANIMATIONS | MATH | BUILTINS | (NUMPY - {"pi"}) | {"linear", "smooth", "Text"}
BLOCKED_SYNTAX = {"While", "Lambda", "Try", "With", "AsyncFor", "Await"}
BLOCKED_CALLS = {"open", "eval", "exec", "compile", "__import__", "getattr", "setattr",
                 "globals", "locals", "input", "breakpoint", "os", "subprocess"}
BLOCKED_ATTRIBUTES = {"background_color", "get_area", "camera", "config"}
METHODS = set("""play wait add remove move_to shift scale stretch rotate next_to align_to
to_edge set_color set_fill set_stroke set_opacity set_z_index arrange copy
get_center get_left get_right get_top get_bottom get_start get_end point_from_proportion
set_points_as_corners set_points_smoothly c2p get_origin""".split()) | CONTAINER_METHODS
NODES = (ast.Module, ast.ImportFrom, ast.Import, ast.alias, ast.ClassDef, ast.FunctionDef, ast.arguments,
         ast.arg, ast.Expr, ast.Assign, ast.Name, ast.Load, ast.Store, ast.Attribute, ast.Call,
         ast.keyword, ast.Constant, ast.BinOp, ast.UnaryOp, ast.Add, ast.Sub, ast.Mult, ast.Div,
         ast.USub, ast.UAdd, ast.Mod, ast.Pow, ast.FloorDiv, ast.AugAssign, ast.If, ast.IfExp,
         ast.Compare, ast.Eq, ast.NotEq, ast.Lt, ast.LtE, ast.Gt, ast.GtE, ast.BoolOp,
         ast.And, ast.Or, ast.Not, ast.ListComp, ast.comprehension, ast.Pass, ast.Dict, ast.Set, ast.Tuple, ast.List, ast.For, ast.Starred, ast.Subscript, ast.Slice)
CONSTANTS = set("""ORIGIN UP DOWN LEFT RIGHT UL UR DL DR PI TAU DEGREES BLUE BLUE_A BLUE_B
BLUE_C BLUE_D BLUE_E RED RED_A RED_B RED_C RED_D RED_E WHITE BLACK GRAY GREY YELLOW
YELLOW_A GOLD GREEN TEAL PURPLE PINK ORANGE MAROON LIGHT_GRAY DARK_GRAY""".split())


def validate_manim(code, labels=()):
    tree = ast.parse(code)
    imports = [node for node in tree.body if isinstance(node, (ast.ImportFrom, ast.Import))]
    classes = [node for node in tree.body if isinstance(node, ast.ClassDef)]
    if (len(classes) != 1 or len(tree.body) != len(imports) + 1
        or sum(getattr(node, "module", None) == "manim" for node in imports) != 1
        or len(imports) not in (1, 2, 3) or tree.body[-1] is not classes[0]):
        raise ValueError("Expected Manim imports followed by one Scene class")
    for imported in imports:
        if isinstance(imported, ast.Import):
            if len(imported.names) != 1 or imported.names[0].name != "numpy" or imported.names[0].asname != "np":
                raise ValueError("Only allowed Manim, math and numpy symbols can be imported")
            continue
        symbols = NUMPY if imported.module == "numpy" else MATH if imported.module == "math" else (
            SHAPES | ANIMATIONS | CONSTANTS | {"Scene", "*", "linear", "smooth", "Text"}
            if imported.module == "manim" else set()
        )
        if imported.level or any(token.asname or token.name not in symbols for token in imported.names):
            raise ValueError("Unsupported import from " + str(imported.module) + ": " +
                             ", ".join(token.name for token in imported.names if token.asname or token.name not in symbols))
    scene = classes[0]
    if (scene.decorator_list or scene.keywords or len(scene.bases) != 1
        or not isinstance(scene.bases[0], ast.Name) or scene.bases[0].id != "Scene"
        or len(scene.body) != 1 or not isinstance(scene.body[0], ast.FunctionDef)):
        raise ValueError("Expected one class extending Scene with a construct method")
    entry = scene.body[0]
    if (entry.name != "construct" or entry.decorator_list or entry.returns
        or ast.unparse(entry.args) != "self"):
        raise ValueError("Expected exactly construct(self) without decorators")
    for node in ast.walk(tree):
        if type(node).__name__ in BLOCKED_SYNTAX or not isinstance(node, NODES):
            raise ValueError("Unsupported Manim syntax: " + type(node).__name__)
        if isinstance(node, ast.Name) and (node.id.startswith("_") or node.id in BLOCKED_CALLS):
            raise ValueError("Unsupported Manim name: " + node.id)
        if isinstance(node, ast.Attribute):
            allowed = (NUMPY if isinstance(node.value, ast.Name) and node.value.id == "np" else METHODS | {"animate"})
            if node.attr in BLOCKED_ATTRIBUTES or node.attr not in allowed or isinstance(node.ctx, ast.Store):
                raise ValueError("Unsupported Manim API: " + node.attr)
        if isinstance(node, ast.comprehension) and node.is_async:
            raise ValueError("Unsupported Manim syntax: async comprehension")
        if isinstance(node, (ast.ImportFrom, ast.Import)) and node not in imports:
            raise ValueError("Only top-level imports are allowed")
        if isinstance(node, ast.FunctionDef) and node is not entry:
            raise ValueError("Nested functions are not supported")
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id == "Text":
                if (not node.args or not isinstance(node.args[0], ast.Constant)
                    or node.args[0].value not in labels):
                    actual = repr(node.args[0].value) if node.args and isinstance(node.args[0], ast.Constant) else "<nonliteral>"
                    raise ValueError("Unsupported Manim label " + actual +
                                     "; exact allowed labels: " + repr(list(labels)))
            if isinstance(node.func, ast.Name) and node.func.id not in FUNCTIONS:
                raise ValueError("Unsupported Manim call: " + node.func.id)
            if not isinstance(node.func, (ast.Name, ast.Attribute)):
                raise ValueError("Unsupported computed call")
            if any(arg.arg is None for arg in node.keywords):
                raise ValueError("Unsupported keyword expansion")
    return scene.name


def unwrap_code_fence(code):
    """Remove transport-only fence lines; preserve the Python body verbatim."""
    lines = code.strip().splitlines()
    if lines and lines[0].strip().casefold() in {"```python", "```py", "```"}:
        lines.pop(0)
    if lines and lines[-1].strip() == "```":
        lines.pop()
    return "\n".join(lines) + "\n"


def render_error(stderr):
    clear = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", stderr)
    diagnoses = [line.strip(" │") for line in clear.splitlines()
                 if re.match(r"^\s*\w*(?:Error|Exception):", line.strip(" │"))]
    return diagnoses[-1] if diagnoses else clear[-1100:]


def render_diagram(code, folder, labels=()):
    folder.mkdir(parents=True, exist_ok=True)
    script = folder / "lesson.py"
    original = code
    code = unwrap_code_fence(code)
    if original.strip() != code.strip():
        (folder / "lesson_transport.txt").write_text(original, encoding="utf-8")
    script.write_text(code, encoding="utf-8")
    name = validate_manim(code, labels)
    sandbox = Path(os.environ.get("BIOVIDEO_SANDBOX", "/autodl-tmp/code2biovideo/sandbox_exec.py"))
    if not sandbox.is_file():
        raise RuntimeError("The existing Manim sandbox launcher is required")
    for phase, quality, fps, dimensions in (
        ("probe", "-ql", 15, "426,240"), ("render", "-qm", 30, "1280,720")
    ):
        output = subprocess.run(
            [sys.executable, str(sandbox), str(folder), "manim", quality, "--fps", str(fps),
             "--resolution", dimensions, "--disable_caching", "--media_dir", phase, script.name, name],
            capture_output=True, timeout=150,
        )
        (folder / (phase + ".log")).write_bytes(output.stdout + output.stderr)
        if output.returncode:
            raise RuntimeError(render_error(output.stderr.decode(errors="replace")))
        path = next((folder / phase).rglob(name + ".mp4"), None)
        if path is None:
            raise RuntimeError("Manim produced no MP4 in " + phase)
        probe(path)
    final = folder / "diagram_raw.mp4"
    shutil.copyfile(path, final)
    return final


def diagram_prompt(labels=None):
    nodes = ", ".join(x.__name__ for x in NODES)
    literals = "See the input scene diagram_labels." if labels is None else repr(list(labels))
    return f"""Return exactly one JSON object {{code: string}} with a complete Python scene.
Put raw Python in the string, with no Markdown fences or explanations. Aim for 45–85
lines; prefer simple shapes, bounded loops, and a small number of animations.
TEXT ALLOWLIST for this scene: {literals}
Each Text call MUST use one exact literal from that allowlist, with identical
capitalization, spelling and punctuation. Do not invent any other in-image text.
If the planned condition label is needed, it is already a timed overlay; no Text call.
If repairing a reported nonallowlisted Text, replace it with an exact allowed label,
or omit that Text if it repeats a condition or adds no new meaning. Keep the objects
and mechanism visible. Do not re-submit the same rejected syntax or disallowed label.
Use one Scene class with construct(self), beginning with from manim import *.
No nested or additional functions, lambdas or helper classes. Use loops inside
construct for repeated operations. Every point/vector has three numeric coordinates
[x, y, 0], even in a flat 2D scene. If using an array constructor use np.array only
after import numpy as np, or explicitly import the allowed function. Do not include
a trailing token or extra brace.
Optionally use from math import {', '.join(sorted(MATH))} (choose needed names);
numpy may be imported as np or with from numpy import <name> using only
{', '.join(sorted(NUMPY))}. All other imports are blocked.
Draw the observable action directly in geometry and fit x=[-5.8,5.8], y=[-3,3].
Use plain Text with only the exact declared diagram_labels; use no numeric labels,
TeX, external assets, network or file access. Use static readable entity captions below
the shapes and a small oxygen legend in unused space. Generic real data may have
units in the surrounding lesson, never invent ticks, rates or measurements.
Present the necessary shapes with self.add at frame zero. Match the declared
condition and caption timing exactly. Use event-aligned calls to self.play and
self.wait. For time-varying conditions, the renderer handles the declared timed
condition label. Do not embed that condition as a permanent Text object.
Show the actual mechanism in geometry, not arrows, highlights, or labels alone.
Use a short, complete code module, avoid needless intermediate declarations and
compute the timeline from the scene duration in seconds.
Time play and wait calls to the scene duration. Use the default dark background.
{DIAGRAM_CLARITY}
Allowed callable names: {', '.join(sorted(FUNCTIONS))}.
Allowed member names: animate, {', '.join(sorted(METHODS))}.
Allowed Python syntax: {nodes}. Use bounded for loops, list comprehensions and
conditional expressions. Forbidden syntax: {', '.join(sorted(BLOCKED_SYNTAX))}.
Forbidden names: {', '.join(sorted(BLOCKED_CALLS))}. Forbidden attributes:
{', '.join(sorted(BLOCKED_ATTRIBUTES))}. Never use Flash or Polygon.get_area.
Never set camera/background_color; this runnable skeleton already has a dark background:
from manim import *
class Lesson(Scene):
    def construct(self):
        mark = Dot(color=BLUE)
        self.add(mark)
        self.play(mark.animate.shift(RIGHT), run_time=1)
        self.wait(1)
When revising, fix the actual defect and retain the previously correct observations."""
