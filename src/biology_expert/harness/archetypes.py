from dataclasses import dataclass
from typing import Callable

from ..flow_chain import FLOW_PROMPT, compile_flow, validate_flow
from ..flow_audit import audit_flow


@dataclass(frozen=True)
class ArchetypePlugin:
    name: str
    capability_summary: str
    ir_prompt: str
    validate: Callable
    compile: Callable
    audit_l0: Callable


class ArchetypeRegistry:
    def __init__(self):
        self.plugins = {}
        self.register(ArchetypePlugin("flow_chain", "Visible-contour anchors are solved automatically at compile time. Rigid subjects, directed energy, matter, signal or inhibition, hidden/dim edges and timed role labels.",
                                      FLOW_PROMPT, validate_flow, compile_flow, audit_flow))

    def register(self, plugin):
        if plugin.name in self.plugins:
            raise ValueError(f"Duplicate archetype {plugin.name}")
        self.plugins[plugin.name] = plugin

    def capability_manifest(self):
        return {p.name: {"summary": p.capability_summary, "ir_prompt": p.ir_prompt}
                for p in self.plugins.values()}
