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
    visual_conventions: str = ""


class ArchetypeRegistry:
    def __init__(self):
        self.plugins = {}
        self.register(ArchetypePlugin("flow_chain", "Visible-contour anchors are solved automatically at compile time. Rigid subjects, directed energy, matter, signal or inhibition, hidden/dim edges and timed role labels.",
                                      FLOW_PROMPT, validate_flow, compile_flow, audit_flow,
                                      "Rigid silhouettes identify subjects in any pose. Edges of one semantic type share a color. Visible inherited edges are complete at opening; a moving highlight shows forward transmission except on inhibition edges."))

        conventions = {
            hinge_valve_aperture.NAME: "At value=0 the cover retains a visible rim 8-10% of the reference height, attached to the top; its leader stays attached. Radial apertures stay concentric; paired pores and paired valve leaflets remain symmetric about the fixed reference.",
            spatial_gradient.NAME: "An open_medium has one center region. Choose selective_membrane with left and right regions for individually labeled concentrations or net migration; use barrier style none for free diffusion.",
        }
        for module, summary in (
            (hinge_valve_aperture, "curtain_cover extends a curved cover down from a persistent upper rim and retracts it over a fixed dome. It does not rotate in 3D. radial_aperture scales a concentric opening in a fixed outer ring. paired_pore opens a central gap between symmetric curved sides. hinged_valve rotates paired leaflets inside a two-wall channel for one-way flow."),
            (spatial_gradient, "open_medium is radial diffusion in one center region. Use selective_membrane for left/right net migration, with barrier style none for a continuous medium and all species permeant. Use equilibrium_exchange for balanced exchange. Particle shapes: circle, square, diamond."),
        ):
            self.register(ArchetypePlugin(module.NAME, summary, module.PROMPT, module.validate, module.compile_ir, module.audit, conventions[module.NAME]))

    def register(self, plugin):
        if plugin.name in self.plugins:
            raise ValueError(f"Duplicate archetype {plugin.name}")
        self.plugins[plugin.name] = plugin

    def capability_manifest(self):
        return {p.name: {"summary": p.capability_summary, "ir_prompt": p.ir_prompt, "visual_conventions":p.visual_conventions}
                for p in self.plugins.values()}
