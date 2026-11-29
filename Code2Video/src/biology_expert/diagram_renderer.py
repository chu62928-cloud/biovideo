"""Restricted Manim diagrams with a low-resolution probe in the existing sandbox."""
import ast
import os
import re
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
FUNCTIONS = SHAPES | ANIMATIONS | {"range", "rate_functions", "linear", "smooth"}
METHODS = set("""play wait add remove move_to shift scale stretch rotate next_to align_to
to_edge set_color set_fill set_stroke set_opacity set_z_index arrange copy
get_center get_left get_right get_top get_bottom get_start get_end point_from_proportion
set_points_as_corners set_points_smoothly c2p get_origin""".split())
NODES = (ast.Module, ast.ImportFrom, ast.alias, ast.ClassDef, ast.FunctionDef, ast.arguments,
         ast.arg, ast.Expr, ast.Assign, ast.Name, ast.Load, ast.Store, ast.Attribute, ast.Call,
         ast.keyword, ast.Constant, ast.BinOp, ast.UnaryOp, ast.Add, ast.Sub, ast.Mult, ast.Div,
         ast.USub, ast.Tuple, ast.List, ast.For, ast.Starred, ast.Subscript, ast.Slice)
CONSTANTS = set("""ORIGIN UP DOWN LEFT RIGHT UL UR DL DR PI TAU DEGREES BLUE BLUE_A BLUE_B
BLUE_C BLUE_D BLUE_E RED RED_A RED_B RED_C RED_D RED_E WHITE BLACK GRAY GREY YELLOW
YELLOW_A GOLD GREEN TEAL PURPLE PINK ORANGE MAROON LIGHT_GRAY DARK_GRAY""".split())


def validate_manim(code):
    tree = ast.parse(code)
    imports = [node for node in tree.body if isinstance(node, ast.ImportFrom)]
    classes = [node for node in tree.body if isinstance(node, ast.ClassDef)]
    if len(imports) != 1 or len(classes) != 1 or len(tree.body) != 2:
        raise ValueError("Expected one Manim import and one Scene class")
    imported = imports[0]
    if (imported.module != "manim" or imported.level or any(
        token.asname or token.name not in FUNCTIONS | CONSTANTS | {"Scene", "*"}
        for token in imported.names
    )):
        raise ValueError("Only allowed Manim symbols can be imported")
    scene = classes[0]
    if (scene.decorator_list or scene.keywords or len(scene.bases) != 1
        or not isinstance(scene.bases[0], ast.Name) or scene.bases[0].id != "Scene"
        or len(scene.body) != 1 or not isinstance(scene.body[0], ast.FunctionDef)):
        raise ValueError("Expected one class extending Scene with a construct method")
    entry = scene.body[0]
    if (entry.name != "construct" or entry.decorator_list or entry.returns
        or ast.unparse(entry.args) != "self"):
        raise ValueError("Expected exactly construct(self) without decorators")
    background_assignments = {
        assignment.targets[0] for assignment in entry.body
        if isinstance(assignment, ast.Assign) and len(assignment.targets) == 1
        and ast.unparse(assignment.targets[0]) == "self.camera.background_color"
        and isinstance(assignment.value, ast.Constant) and isinstance(assignment.value.value, str)
        and re.fullmatch(r"#[0-9A-Fa-f]{6}", assignment.value.value)
    }
    background_nodes = background_assignments | {node.value for node in background_assignments}
    for node in ast.walk(tree):
        if not isinstance(node, NODES):
            raise ValueError("Unsupported Manim syntax: " + type(node).__name__)
        if isinstance(node, ast.Name) and node.id.startswith("_"):
            raise ValueError("Private names are prohibited")
        if isinstance(node, ast.Attribute) and node not in background_nodes and (
                node.attr not in METHODS | {"animate", "linear", "smooth"}
                                                or isinstance(node.ctx, ast.Store)):
            raise ValueError("Unsupported Manim API: " + node.attr)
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


def diagram_prompt():
    return f"""Return JSON {{code: string}} containing a complete Manim Python scene.
Use exactly 'from manim import *' and one class extending Scene with construct(self).
Draw the observable action directly using geometry or color. Fit within x=[-5.8,5.8],
y=[-3,3]. Use no text, numbers, TeX, external assets or arbitrary imports.
An explanation is added in a separate overlay. No axes with numbers or invented
quantitative values. Time play and wait calls to match scene duration. Use a dark
background, no cuts, and clear color contrast. Allowed callable symbols:
{', '.join(sorted(FUNCTIONS))}. Allowed method names: {', '.join(sorted(METHODS))}.
Use only assignments, playback calls, simple numeric expressions and optionally short
for loops over range with literal integer bounds. Never use while, conditional
expressions, comprehensions, helper functions or unsupported math calls.
Use qualitative motion cues without encoding fabricated values or rate ratios.
Default background is black. Optional self.camera.background_color allows a literal hex color.
Use no numpy calls or helpers. When given a failed script, repair only the measured defect."""

