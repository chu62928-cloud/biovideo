"""Run the single budget-bounded D01 evaluation with the existing server settings."""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse

HERE = Path(__file__).resolve().parent
REQUEST = ("Explain how the shape of a mature human red blood cell helps it transport oxygen. "
           "Show its biconcave shape, clarify the qualitative surface-area-to-volume relationship "
           "for a similarly sized sphere, and show how deformability helps it pass through narrow "
           "capillaries. Avoid implying that shape binds oxygen, or that an illustration is a measurement.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--settings", type=Path,
                        default=Path("/autodl-tmp/code2biovideo/.env"))
    parser.add_argument("--wan-config", type=Path)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    settings = os.environ.copy()
    for line in args.settings.read_text().splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith("#") and "=" in stripped:
            key, value = stripped.split("=", 1)
            settings.setdefault(key, value)
    if args.wan_config and not settings.get("WAN_WORKSPACE_ID"):
        conf = json.loads(args.wan_config.read_text())
        host = urlparse(conf["base_url"]).hostname
        if not host or not host.endswith(".cn-beijing.maas.aliyuncs.com"):
            raise ValueError("Expected the previously verified Beijing Wan workspace")
        settings["WAN_WORKSPACE_ID"] = host.split(".")[0]
    settings.setdefault("DEEPSEEK_THINKING", "disabled")
    settings["QWEN_MODEL"] = os.environ.get("QWEN_MODEL", "qwen3.8-27b")
    settings["PATH"] = str(Path(sys.executable).parent) + os.pathsep + settings["PATH"]
    command = [sys.executable, str(HERE.parents[1] / "generate_biology_video.py"),
               "--engine", "v6", "--require-mixed", "--request", REQUEST, "--duration", "18",
               "--output", str(args.output)]
    if args.resume:
        command.append("--resume")
    subprocess.run(command, env=settings, check=True)


if __name__ == "__main__":
    main()

