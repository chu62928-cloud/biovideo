"""Compare anonymous clean opening frames against a shared reference and teaching goal."""
import argparse
from pathlib import Path

from biology_expert.recognition import assess_plate, reference_landmarks
from biology_expert.v6_models import PhaseModels
from biology_expert.v6_state import save


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", required=True, type=Path)
    parser.add_argument("--goal", required=True)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("frames", nargs="+", type=Path)
    args = parser.parse_args()
    models = PhaseModels(args.out, 1, {"qwen_limit": 1 + 2 * len(args.frames)})
    criteria = reference_landmarks(models, args.goal, args.reference)
    save(args.out / "criteria.json", criteria)
    for i, frame in enumerate(args.frames, 1):
        result = assess_plate(models, frame, args.reference, criteria, args.out / f"candidate_{i}.json")
        print(frame.name, result["verdict"], flush=True)


if __name__ == "__main__":
    main()
