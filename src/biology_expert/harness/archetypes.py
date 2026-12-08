from dataclasses import dataclass
from typing import Callable

from ..flow_chain import FLOW_PROMPT, compile_flow, validate_flow
from ..flow_audit import audit_flow
from .. import hinge_valve_aperture, spatial_gradient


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

        for module, summary in (
            (hinge_valve_aperture, "Fixed reference with timed covering, concentric aperture, paired pore or hinged valve."),
            (spatial_gradient, "Conserved individual particles in open diffusion, selective membranes or balanced exchange."),
        ):
            self.register(ArchetypePlugin(module.NAME, summary, module.PROMPT, module.validate, module.compile_ir, module.audit))

    def register(self, plugin):
        if plugin.name in self.plugins:
            raise ValueError(f"Duplicate archetype {plugin.name}")
        self.plugins[plugin.name] = plugin

    def capability_manifest(self):
        return {p.name: {"summary": p.capability_summary, "ir_prompt": p.ir_prompt}
                for p in self.plugins.values()}
