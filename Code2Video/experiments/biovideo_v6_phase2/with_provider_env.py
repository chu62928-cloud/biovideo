"""Load the existing server providers, then launch the normal video CLI."""
import argparse
import json
import os
import sys
from pathlib import Path
from urllib.parse import urlparse


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--settings", type=Path, required=True)
    parser.add_argument("--wan-config", type=Path, required=True)
    parser.add_argument("cli", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    settings = os.environ.copy()
    for line in args.settings.read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.lstrip().startswith("#") and "=" in line:
            name, value = line.split("=", 1)
            settings.setdefault(name.strip(), value.strip())
    host = urlparse(json.loads(args.wan_config.read_text())["base_url"]).hostname
    if not host or not host.endswith(".cn-beijing.maas.aliyuncs.com"):
        raise ValueError("Expected the configured Beijing Wan workspace")
    settings.setdefault("WAN_WORKSPACE_ID", host.split(".")[0])
    settings["QWEN_MODEL"] = settings.get("BIOVIDEO_QWEN_MODEL", "qwen3.8-27b")
    cli = args.cli[1:] if args.cli[:1] == ["--"] else args.cli
    os.execve(sys.executable, [sys.executable, "generate_biology_video.py", *cli], settings)


if __name__ == "__main__":
    main()
