from copy import deepcopy
from dataclasses import replace

import pytest
from biology_expert.harness.archetypes import ArchetypeRegistry
from test_harness_loop import Fixture


plugins=ArchetypeRegistry().plugins


def example(name):
    return deepcopy(next(iter(plugins[name].example_specs.values())))


def test_registered_examples():
    for plugin in plugins.values():
        assert plugin.example_specs
        for spec in plugin.example_specs.values():
            assert plugin.validate(spec)["archetype"]==plugin.name


def broken_gradient():
    ir=deepcopy(plugins["spatial_gradient"].example_specs["equilibrium_exchange"])
    ir["regions"][0]["side"]="center"
    ir["phases"][0]["process"]="diffuse"
    ir["species"][0]["final_counts"]["right"]=4
    return ir


def test_batch_errors():
    flow=example("flow_chain")
    flow["initial_state"]="visible"
    flow["edges"][0]["edge_type"]="unknown"
    flow["nodes"].append(dict(flow["nodes"][0],id="extra"))
    cover=example("hinge_valve_aperture")
    cover["auxiliary_structures"]=[dict(id="aux",side="center",label="Cue",color="#123456",role="context")]
    cover["transitions"].append(dict(id="bad",start_frac=.5,end_frac=1,to_value=2))
    for ir,expected in ((flow,("inside each edges[i]","edge_type","unconnected")),
                        (cover,("side","overlaps","to_value")),
                        (broken_gradient(),("regions[*].side","process","difference=-4"))):
        with pytest.raises(ValueError) as exc:
            plugins[ir["archetype"]].validate(ir)
        assert all(text in str(exc.value) for text in expected)


def test_defaults():
    for name,keys in (("flow_chain",["node_events"]),("hinge_valve_aperture",["auxiliary_structures","label_events","flow_cue"]),
                      ("spatial_gradient",["label_events"])):
        ir=example(name)
        for k in keys:
            ir.pop(k,None)
        normalized=plugins[name].validate(ir)
        for k in keys:
            assert normalized[k]==(None if k=="flow_cue" else [])


def test_batch_correction_then_review(tmp_path):
    fx=Fixture(tmp_path)
    name="spatial_gradient"
    fx.registry.plugins[name]=replace(plugins[name],compile=lambda spec,*_:spec,audit_l0=lambda *_:{"passed":True})
    fx.runner.ledger.sync(dict(scene_id="a",archetype=name))
    good=plugins[name].example_specs["equilibrium_exchange"]
    fx.actions=[("update_scene_spec",dict(scene_id="a",archetype=name,spec=spec)) for spec in (broken_gradient(),good)]
    fx.actions+= [(k,dict(scene_id="a")) for k in ("render_and_check_l0","request_l1_review")]
    fx.verdicts=["PASS"]
    fx.runner.producer.run(fx.runner,"a")
    assert not fx.actions and fx.runner.ledger.scene("a")["status"]=="APPROVED"
