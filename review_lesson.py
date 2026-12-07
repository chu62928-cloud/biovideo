"""Local teacher review of a completed V6 run. See the development notes."""
import argparse
import hashlib
import json
from pathlib import Path
from typing import TypedDict

from filelock import FileLock
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt


class Review(TypedDict, total=False):
    video: str
    sha256: str
    decision: str
    note: str


def teacher_review(state: Review):
    answer = interrupt({"video": state["video"], "sha256": state["sha256"]})
    return {"decision": answer["decision"], "note": answer["note"]}


def candidate(root):
    result = json.loads((root / "result.json").read_text(encoding="utf-8"))
    # The V6.6.1 handoff stores the same bindings under shorter field names.
    status = result.get("release_status", result.get("status"))
    if result.get("release_approved") is not True or status != "VIDEO_APPROVED":
        raise ValueError("This video has not passed the automatic course checks.")
    name = result.get("video_path", result.get("video"))
    if not isinstance(name, str) or not name:
        raise ValueError("The task has no video path.")
    video = (root / name).resolve()
    if not video.is_relative_to(root) or not video.is_file():
        raise ValueError("Expected a video file inside the task directory.")
    with video.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest != result.get("video_sha256", result.get("sha256")):
        raise ValueError("The video does not match the hash in result.json.")
    return {"video": video.relative_to(root).as_posix(), "sha256": digest}


def review(root, decision=None, expected=None, note=""):
    root = root.resolve(strict=True)
    if decision not in (None, "accept", "revise") or (decision == "revise" and not note.strip()):
        raise ValueError("Choose accept or provide a reason for revise.")
    with FileLock(root / ".teacher-review.lock", timeout=10):
        artifact = candidate(root)
        if decision and expected != artifact["sha256"]:
            raise ValueError("The decision must identify the reviewed video hash.")
        graph = StateGraph(Review)
        graph.add_node("teacher", teacher_review)
        graph.add_edge(START, "teacher")
        graph.add_edge("teacher", END)
        with SqliteSaver.from_conn_string(str(root / "teacher_review.sqlite")) as saver:
            app = graph.compile(checkpointer=saver)
            config = {"configurable": {"thread_id": artifact["sha256"]}}
            state = app.get_state(config)
            if not state.values:
                if decision:
                    raise ValueError("Open this candidate for review before submitting a decision.")
                app.invoke(artifact, config)
            elif decision and state.next:
                app.invoke(Command(resume={"decision": decision, "note": note}), config)
            elif decision and (decision, note) != (state.values["decision"], state.values["note"]):
                raise ValueError("A different decision was already recorded for this video.")
            values = app.get_state(config).values
            return dict(values, status=values.get("decision", "pending"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("--decision", choices=["accept", "revise"])
    parser.add_argument("--sha256")
    parser.add_argument("--note", default="")
    args = parser.parse_args()
    try:
        print(json.dumps(review(args.run, args.decision, args.sha256, args.note), ensure_ascii=False))
    except (ValueError, OSError) as error:
        parser.exit(1, f"{error}\n")
