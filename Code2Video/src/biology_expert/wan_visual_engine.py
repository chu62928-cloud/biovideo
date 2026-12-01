"""Wan text-to-image and approved-keyframe image-to-video."""
import base64
import json
import os
import re
import time
from pathlib import Path
from urllib.parse import urlparse

import requests
from PIL import Image

from .state import digest
from .transport import http_status, is_transient
from .v6_models import _require
from .v6_state import load, save
from .visual_spec import FULL_SUBJECT_FRAMING, negative_prompt, visual_prompt

IMAGE_MODEL = "wan2.6-t2i"
VIDEO_MODEL = "wan3.0-video"


class WanError(RuntimeError):
    def __init__(self, code):
        self.provider_code = str(code)
        super().__init__("Wan service: " + self.provider_code)


class WanVisualEngine:
    def __init__(self, ledger, session=None):
        self.ledger = ledger
        self.session = session or requests.Session()

    def image_request(self, scene, spec):
        prompt = visual_prompt(spec, moving=False, scene=scene)
        return {"model": IMAGE_MODEL,
                "input": {"messages": [{"role": "user", "content": [{"text": prompt}]}]},
                "parameters": {"size": "1600*900", "n": 1, "watermark": False,
                               "prompt_extend": False, "negative_prompt": negative_prompt(spec, scene)}}

    def video_request(self, scene, spec, keyframe):
        # Wan3.0 does not document a negative_prompt parameter.
        return {"model": VIDEO_MODEL,
                "input": {"prompt": visual_prompt(spec, moving=True, scene=scene),
                          "media": [{"type": "first_frame", "url":
                                     "data:image/png;base64," + base64.b64encode(keyframe.read_bytes()).decode()}]},
                "parameters": {"resolution": "480P", "duration": 5, "ratio": "adaptive",
                               "audio": False, "watermark": False, "prompt_extend": False}}

    def keyframe(self, scene, spec, folder):
        payload = self.image_request(scene, spec)
        prompt = payload["input"]["messages"][0]["content"][0]["text"]
        path = folder / "keyframe.png"
        link, meta = self._request("wan_t2i", scene["scene_id"], folder, payload, prompt, digest(payload))
        if not path.exists():
            download = folder / "keyframe_download"
            self._download(link, download)
            with Image.open(download) as image:
                if abs(image.width / image.height - 16 / 9) > .03:
                    raise WanError("UNEXPECTED_IMAGE_RATIO")
                image.convert("RGB").save(path)
        save(folder / "keyframe_asset.json", meta | {"sha256": digest(path), "path": path.name})
        return path

    def motion(self, scene, spec, keyframe, approval, folder):
        if (approval.get("passed") is not True or approval.get("spatial_topology_pass") is not True
            or approval.get("keyframe_sha256") != digest(keyframe)):
            raise ValueError("Image-to-video requires this exact approved keyframe")
        payload = self.video_request(scene, spec, keyframe)
        prompt = payload["input"]["prompt"]
        path = folder / "wan_raw.mp4"
        identity = digest({"prompt": prompt, "keyframe_sha256": digest(keyframe)})
        link, meta = self._request("wan_i2v", scene["scene_id"], folder, payload, prompt, identity)
        if not path.exists():
            self._download(link, path)
        save(folder / "video_asset.json", meta | {"sha256": digest(path), "path": path.name,
             "keyframe_source": approval.get("keyframe_source", "wan_t2i")})
        return path

    def _request(self, provider, scene_id, folder, payload, prompt, identity=None):
        _require(("DASHSCOPE_API_KEY", "WAN_WORKSPACE_ID"))
        workspace = os.environ["WAN_WORKSPACE_ID"]
        if not re.fullmatch(r"[a-zA-Z0-9-]+", workspace):
            raise ValueError("Invalid WAN_WORKSPACE_ID")
        base = f"https://{workspace}.cn-beijing.maas.aliyuncs.com/api/v1"
        headers = {"Authorization": "Bearer " + os.environ["DASHSCOPE_API_KEY"],
                   "Content-Type": "application/json"}
        folder.mkdir(parents=True, exist_ok=True)
        submission = folder / f"{provider}_submission.json"
        identity = identity or digest(prompt)
        existing = load(submission)
        if existing and existing["sha256"] != identity:
            raise ValueError("Wan request changed inside an immutable attempt")
        if existing and existing.get("response"):
            value = existing["response"]
        else:
            if existing:
                raise WanError("AMBIGUOUS_SUBMISSION")
            def send(call_id):
                save(submission, {"sha256": identity, "call_id": call_id, "prompt": prompt})
                video = provider == "wan_i2v"
                endpoint = ("video-generation/video-synthesis" if video else
                            "multimodal-generation/generation")
                response = self.session.post(
                    base + "/services/aigc/" + endpoint, json=payload,
                    headers=headers | ({"X-DashScope-Async": "enable"} if video else {}),
                    timeout=120, allow_redirects=False,
                )
                try:
                    reply = response.json()
                except ValueError:
                    response.raise_for_status()
                    raise
                response.raise_for_status()
                if reply.get("code") or not isinstance(reply.get("output"), dict):
                    raise WanError(reply.get("code") or "MISSING_OUTPUT")
                save(submission, {"sha256": identity, "call_id": call_id, "prompt": prompt,
                                  "response": reply})
                return reply, reply.get("usage"), {"request_id": reply.get("request_id"),
                       "task_id": reply["output"].get("task_id"), "model": payload["model"]}
            def retry_submit(error):
                # A lost response may hide a submitted generation. Only repeat known rejections
                # or connection failures that occurred before sending the POST.
                return is_transient(error) and (http_status(error) is not None or
                                                isinstance(error, requests.ConnectTimeout))
            value = self.ledger.call(provider, "submit", scene_id, {"input_sha256": identity},
                                     send, retryable=retry_submit)
            existing = load(submission)
        if provider == "wan_t2i":
            images = [item["image"] for choice in value["output"].get("choices", [])
                      for item in choice["message"]["content"] if item.get("image")]
            if len(images) != 1:
                raise WanError("MISSING_IMAGE")
            return images[0], {"model": payload["model"], "prompt": prompt,
                              "request_id": value.get("request_id"), "usage": value.get("usage")}
        task_id = value["output"]["task_id"]
        if not re.fullmatch(r"[a-zA-Z0-9-]+", task_id):
            raise WanError("INVALID_TASK_ID")
        status_path = folder / "wan_i2v_status.json"
        status = load(status_path, {})
        for _ in range(120):
            if status.get("output", {}).get("task_status") in {"SUCCEEDED", "FAILED", "CANCELED", "UNKNOWN"}:
                break
            def poll():
                response = self.session.get(base + "/tasks/" + task_id, headers=headers, timeout=30,
                                            allow_redirects=False)
                response.raise_for_status()
                return response.json()

            status = self.ledger.poll((existing or {}).get("call_id"), poll)
            save(status_path, status)
            if status.get("output", {}).get("task_status") in {"PENDING", "RUNNING"}:
                time.sleep(5)
        output = status.get("output", {})
        if output.get("task_status") != "SUCCEEDED" or not output.get("video_url"):
            raise WanError(output.get("code") or output.get("task_status") or "POLL_INCOMPLETE")
        usage = status.get("usage")
        for row in self.ledger.rows:
            if row.get("task_id") == task_id:
                row.update(usage=usage, task_status="SUCCEEDED")
                save(self.ledger.path, self.ledger.rows)
        return output["video_url"], {"model": payload["model"], "prompt": prompt,
                                     "task_id": task_id, "usage": usage}

    def _download(self, url, path):
        if urlparse(url).scheme != "https":
            raise WanError("INSECURE_OUTPUT_URL")
        working = path.with_suffix(".partial")
        with self.session.get(url, timeout=90, stream=True, allow_redirects=False) as result:
            result.raise_for_status()
            if result.status_code != 200:
                raise WanError("OUTPUT_DOWNLOAD_FAILED")
            with working.open("wb") as target:
                for chunk in result.iter_content(chunk_size=1 << 18):
                    target.write(chunk)
        os.replace(working, path)


def review_keyframe(models, scene, spec, keyframe, *, references=()):
    from .scene_plan import MICRO, infer_visual_scale, locked_layer_palette, scope_entity_style_guide
    from .visual_spec import MACRO_GUIDANCE, MICRO_GUIDANCE, MORPHOLOGY_FIDELITY

    guide = scope_entity_style_guide(scene, scene.get("entity_style_guide", []))
    scale = infer_visual_scale(scene, guide)
    palette = locked_layer_palette(scene, guide) if scale == MICRO else []
    context = {"entity_style_guide": guide, "visual_scale": scale, "locked_layer_palette": palette,
               "visual_morphology_reference": scope_entity_style_guide(
                   scene, scene.get("visual_morphology_reference", [])),
               "entity_visual_anchor": scene.get("entity_visual_anchor", {}), "entity_morphology": spec["entity_morphology"],
               "forbidden_errors": scene["observable_contract"]["forbidden_errors"],
               "initial_state": scene["observable_contract"]["initial_state"]}
    prompt = """Inspect this actual no-text biomedical image.
Return JSON {morphology_pass:bool,no_embedded_text_pass:bool,spatial_topology_pass:bool,
actionable_fix:string,entity_appearances:[{entity,outline_geometry,layer_order,material,layer_palette:[HEX]}]}.
For approved core subjects visible in the scoped style guide, describe their observed
invariant appearance in entity_appearances. List exact declared HEX colors by layer,
outermost first. Describe the outer contour, layer order and material without current
size, pose, motion, orientation or direction. Omit entities you cannot characterize.
Independently verify the visible object morphology, absence of text,
and containment, attachment and connectivity relationships. For a stated containment or connection, the entire subject and relevant boundaries
must visibly demonstrate the specified spatial relationship. Reject separated boundaries,
missing contacts, or subjects in front of or outside their required enclosing space. Ambiguous or uninspectable containment must fail.
On a topology failure, name the concrete composition change needed. Isolated subjects with
no container must still have coherent spatial relationships.
Context: """ + json.dumps(context, ensure_ascii=False)
    prompt += "\n" + MORPHOLOGY_FIDELITY + (
        " Set morphology_pass = false if the actual image violates that geometry, topology or appearance."
    )
    prompt += "\n" + FULL_SUBJECT_FRAMING + (
        " If an external subject is clipped at the tip, apex, base or a key moving end, "
        "set spatial_topology_pass = false and ask for wider framing."
    )
    prompt += "\n" + (MICRO_GUIDANCE if scale == MICRO else MACRO_GUIDANCE)
    if references:
        from .textbook_figures import ROLE_GUIDANCE

        prompt += "\n" + ROLE_GUIDANCE
    review = models.vision("keyframe_review", prompt, keyframe, scene["scene_id"],
                           **({"references": references} if references else {}))
    flags = ("morphology_pass", "no_embedded_text_pass", "spatial_topology_pass")
    if context["entity_visual_anchor"]:
        review["entity_visual_anchor"] = context["entity_visual_anchor"]
    return review | {"visual_scale": scale, "locked_layer_palette": palette, "keyframe_sha256": digest(keyframe), "textbook_reference_sha256": [digest(path) for path in references],
                     "passed": all(review.get(name) is True for name in flags)}
