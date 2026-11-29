"""Restricted Manim diagrams with a low-resolution probe in the existing sandbox."""
import ast
import os
import shutil
import subprocess
import sys
from pathlib import Path

from .code2video_adapter import probe

SHAPES = set("""Circle Dot Ellipse Line DashedLine Polygon Rectangle RoundedRectangle Square
Arc Arrow DoubleArrow Annulus Triangle VMobject VGroup Group NumberLine Axes
SurroundingRectangle""".split())
ANIMATIONS = set("""Create Uncreate FadeIn FadeOut GrowFromCenter GrowArrow Transform
ReplacementTransform TransformFromCopy MoveAlongPath Indicate AnimationGroup LaggedStart""".split())
MATH = {"sqrt", "sin", "cos", "tan", "asin", "acos", "atan2", "hypot"}
BUILTINS = {"range", "abs", "min", "max", "round", "len", "enumerate", "zip", "sum"}
FUNCTIONS = SHAPES | ANIMATIONS | MATH | BUILTINS | {"linear", "smooth"}
BLOCKED_SYNTAX = {"While", "Import", "Lambda", "Try", "With", "AsyncFor", "Await"}
BLOCKED_CALLS = {"open", "eval", "exec", "compile", "__import__", "getattr", "setattr",
                 "globals", "locals", "input", "breakpoint", "os", "subprocess"}
BLOCKED_ATTRIBUTES = {"background_color", "get_area", "camera", "config"}
METHODS = set("""play wait add remove move_to shift scale stretch rotate next_to align_to
to_edge set_color set_fill set_stroke set_opacity set_z_index arrange copy
get_center get_left get_right get_top get_bottom get_start get_end point_from_proportion
set_points_as_corners set_points_smoothly c2p get_origin append""".split())
NODES = (ast.Module, ast.ImportFrom, ast.alias, ast.ClassDef, ast.FunctionDef, ast.arguments,
         ast.arg, ast.Expr, ast.Assign, ast.Name, ast.Load, ast.Store, ast.Attribute, ast.Call,
         ast.keyword, ast.Constant, ast.BinOp, ast.UnaryOp, ast.Add, ast.Sub, ast.Mult, ast.Div,
         ast.USub, ast.UAdd, ast.Mod, ast.Pow, ast.FloorDiv, ast.AugAssign, ast.If, ast.IfExp,
         ast.Compare, ast.Eq, ast.NotEq, ast.Lt, ast.LtE, ast.Gt, ast.GtE, ast.BoolOp,
         ast.And, ast.Or, ast.Not, ast.ListComp, ast.comprehension, ast.Pass, ast.Tuple, ast.List, ast.For, ast.Starred, ast.Subscript, ast.Slice)
CONSTANTS = set("""ORIGIN UP DOWN LEFT RIGHT UL UR DL DR PI TAU DEGREES BLUE BLUE_A BLUE_B
BLUE_C BLUE_D BLUE_E RED RED_A RED_B RED_C RED_D RED_E WHITE BLACK GRAY GREY YELLOW
YELLOW_A GOLD GREEN TEAL PURPLE PINK ORANGE MAROON LIGHT_GRAY DARK_GRAY""".split())


def validate_manim(code):
    tree = ast.parse(code)
    imports = [node for node in tree.body if isinstance(node, ast.ImportFrom)]
    classes = [node for node in tree.body if isinstance(node, ast.ClassDef)]
    if (len(classes) != 1 or len(tree.body) != len(imports) + 1
        or sum(node.module == "manim" for node in imports) != 1
        or len(imports) not in (1, 2) or tree.body[-1] is not classes[0]):
        raise ValueError("Expected Manim imports followed by one Scene class")
    for imported in imports:
        symbols = MATH if imported.module == "math" else (
            SHAPES | ANIMATIONS | CONSTANTS | {"Scene", "*", "linear", "smooth"}
            if imported.module == "manim" else set()
        )
        if imported.level or any(token.asname or token.name not in symbols for token in imported.names):
            raise ValueError("Only allowed Manim and math symbols can be imported")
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
        if isinstance(node, ast.Attribute) and (node.attr in BLOCKED_ATTRIBUTES
                or node.attr not in METHODS | {"animate"} or isinstance(node.ctx, ast.Store)):
            raise ValueError("Unsupported Manim API: " + node.attr)
        if isinstance(node, ast.comprehension) and node.is_async:
            raise ValueError("Unsupported Manim syntax: async comprehension")
        if isinstance(node, ast.ImportFrom) and node not in imports:
            raise ValueError("Only top-level imports are allowed")
        if isinstance(node, ast.FunctionDef) and node is not entry:
            raise ValueError("Nested functions are not supported")
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id not in FUNCTIONS:
                raise ValueError("Unsupported Manim call: " + node.func.id)
            if not isinstance(node.func, (ast.Name, ast.Attribute)):
                raise ValueError("Unsupported computed call")
            if any(arg.arg is None for arg in node.keywords):
                raise ValueError("Unsupported keyword expansion")
    return scene.name


def render_diagram(code, folder):
    folder.mkdir(parents=True, exist_ok=True)
    script = folder / "lesson.py"
    script.write_text(code, encoding="utf-8")
    name = validate_manim(code)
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
            raise RuntimeError(output.stderr.decode(errors="replace")[-1600:])
        path = next((folder / phase).rglob(name + ".mp4"), None)
        if path is None:
            raise RuntimeError("Manim produced no MP4 in " + phase)
        probe(path)
    final = folder / "diagram_raw.mp4"
    shutil.copyfile(path, final)
    return final


DIFFUSION_RULE = """For a surface-area-to-volume gas exchange comparison, animate
visible gas particles crossing each actual membrane from one side to the other.
Use side-by-side comparable shapes. Show diffusion at visibly more membrane sites
on the biconcave side under the same schematic conditions. Do not encode a measured
particle count, numerical flux ratio, values or axis ticks. Never substitute an outline
highlight, fade, arrow, or caption for particles actually moving across the membrane."""


def diagram_prompt():
    nodes = ", ".join(x.__name__ for x in NODES)
    return f"""Return JSON {{code: string}} containing a complete Manim Python scene.
Use one Scene class with construct(self), beginning with from manim import *.
Optionally import only {', '.join(sorted(MATH))} with from math import ... .
Draw the observable action directly in geometry and fit x=[-5.8,5.8], y=[-3,3].
Use no embedded text, numeric labels, TeX, external assets, network or file access.
Time play and wait calls to the scene duration. Use the default dark background.
{DIFFUSION_RULE}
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
