"""The model selects tools. State and resource limits bound each wake-up."""
import json
from collections import deque

from ..v6_models import BudgetExhausted

TERMINAL = {"APPROVED","PENDING_L1_REVIEW","CAPABILITY_GAP","STOPPED_BUDGET"}


class SceneProducerAgent:
    def __init__(self, models, max_steps=12):
        self.models = models
        self.max_steps = max_steps

    def run(self, runner, sid):
        observations = deque(maxlen=4)
        stalled = 0
        previous_stalled_call = None
        for step in range(self.max_steps):
            if runner.ledger.scene(sid)["status"] in TERMINAL:
                return
            before = runner.state_key(sid)
            state = runner.inspect(sid)
            manifest = runner.registry.capability_manifest()
            plugin = manifest.get(state["contract"].get("archetype"), {})
            context = {"ir_prompt":plugin.get("ir_prompt"),"example_specs":plugin.get("example_specs",{}),"scene":state,"tools":runner.tools.schemas,
                       "visual_conventions":plugin.get("visual_conventions"),"observations":list(observations)}
            try:
                choice = self.models.ask("scene_producer",
                    "Use the precomputed scene.contract.states start_frac/end_frac boundaries for transitions, edges, phases, node_events and label_events. Correct all numbered errors together in the next update_scene_spec; check hierarchy, coupled modes and conserved counts against example_specs. After render_and_check_l0 succeeds immediately request_l1_review before editing or rendering again. When scene.draft is empty, first call update_scene_spec with the complete spec matching ir_prompt. Render only after saving, when the fingerprint is new or unrendered. update_scene_spec only saves a draft. render_and_check_l0 builds the video from that draft using the current compiler. request_l1_review obtains a verdict. Do not resubmit an already saved draft. Read all findings. Choose one available tool. Return JSON {tool,arguments}. "
                    "Compare current_build_fingerprint with the active candidate. A changed build can render the existing valid spec with updated compiler capabilities. Only edit semantics if needed. Combine orthogonal edits before rendering. Escalate incompatible contracts or report missing capabilities.",
                    context,sid)
                if state["status"]=="RENDERED_L0_PASS":
                    choice={"tool":"request_l1_review","arguments":{"scene_id":sid}}
                result = runner.invoke(sid,choice.get("tool"),choice.get("arguments"))
            except BudgetExhausted as error:
                runner.stop(sid,str(error))
                return
            name = choice.get("tool")
            if step+1==self.max_steps and name=="render_and_check_l0" and result.get("ok") and result.get("report",{}).get("passed"):
                review_args={"scene_id":sid}
                try:
                    review=runner.invoke(sid,"request_l1_review",review_args)
                except BudgetExhausted as error:
                    runner.stop(sid,str(error))
                    return
                result={"ok":True,"candidate_id":result["candidate_id"],"review":review.get("verdict"),
                        "report":review.get("report",review)}
            if name == "inspect_scene_state" and "error" not in result:
                summary = {"inspected":True}
            elif len(json.dumps(result)) > 1500:
                keys = ("ok","error","verdict","candidate_id","actionable_fix","findings","issues","passed")
                summary = {k:v for source in (result,result.get("report",{})) for k,v in source.items() if k in keys}
            else:
                summary = result
            observations.append({"tool":name,"result":summary})
            stalled = stalled+1 if runner.state_key(sid)==before else 0
            call = (choice.get("tool"),choice.get("arguments"))
            if stalled and (call == previous_stalled_call or stalled >= 4):
                runner.stop(sid,f"{stalled} steps without state progress")
                return
            previous_stalled_call = call if stalled else None
        if runner.ledger.scene(sid)["status"] not in TERMINAL:
            runner.stop(sid,"producer step budget exhausted")
