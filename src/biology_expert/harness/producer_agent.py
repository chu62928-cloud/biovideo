"""The model selects tools. State and resource limits bound each wake-up."""
from ..v6_models import BudgetExhausted

TERMINAL = {"APPROVED","PENDING_L1_REVIEW","CAPABILITY_GAP","STOPPED_BUDGET"}


class SceneProducerAgent:
    def __init__(self, models, max_steps=8):
        self.models = models
        self.max_steps = max_steps

    def run(self, runner, sid):
        observations = []
        stalled = 0
        previous_stalled_call = None
        for _ in range(self.max_steps):
            if runner.ledger.scene(sid)["status"] in TERMINAL:
                return
            before = runner.state_key(sid)
            state = runner.inspect(sid)
            manifest = runner.registry.capability_manifest()
            plugin = manifest.get(state["contract"].get("archetype"), {})
            context = {"ir_prompt":plugin.get("ir_prompt"),"scene":state,"tools":runner.tools.schemas,
                       "archetypes":manifest,"observations":observations}
            try:
                choice = self.models.ask("scene_producer",
                    "When scene.draft is empty, first call update_scene_spec with the complete spec matching ir_prompt. Render only after saving, when the fingerprint is new or unrendered. update_scene_spec only saves a draft. render_and_check_l0 builds the video from that draft using the current compiler. request_l1_review obtains a verdict. Do not resubmit an already saved draft. Read all findings. Choose one available tool. Return JSON {tool,arguments}. "
                    "Compare current_build_fingerprint with the active candidate. A changed build can render the existing valid spec with updated compiler capabilities. Only edit semantics if needed. Combine orthogonal edits before rendering. Escalate incompatible contracts or report missing capabilities.",
                    context,sid)
                result = runner.invoke(sid,choice.get("tool"),choice.get("arguments"))
            except BudgetExhausted as error:
                runner.stop(sid,str(error))
                return
            observations.append({"choice":choice,"result":result})
            stalled = stalled+1 if runner.state_key(sid)==before else 0
            call = (choice.get("tool"),choice.get("arguments"))
            if stalled and (call == previous_stalled_call or stalled >= 4):
                runner.stop(sid,f"{stalled} steps without state progress")
                return
            previous_stalled_call = call if stalled else None
        if runner.ledger.scene(sid)["status"] not in TERMINAL:
            runner.stop(sid,"producer step budget exhausted")
