"""Download the exact upstream source and set up an isolated offline-demo runtime."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import venv
from upstream import PIN, load


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream", type=Path, help="Use an existing clean checkout instead of downloading")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    upstream = args.upstream.resolve() if args.upstream else root / "vendor/ai-hedge-fund"
    if not upstream.exists():
        upstream.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "clone", "--no-checkout", "https://github.com/virattt/ai-hedge-fund.git", str(upstream)], check=True)
        subprocess.run(["git", "-C", str(upstream), "checkout", "--detach", PIN], check=True)
    # Verify using stdlib-only checks before importing any upstream application code.
    actual = subprocess.check_output(["git", "-C", str(upstream), "rev-parse", "HEAD"], text=True).strip()
    dirty = subprocess.check_output(["git", "-C", str(upstream), "status", "--porcelain", "--untracked-files=no"], text=True)
    if actual != PIN or dirty:
        raise SystemExit("Upstream differs from the evaluated revision; refusing to reset or overwrite it")
    environment = root / ".venv"
    venv.EnvBuilder(with_pip=True).create(environment)
    python = environment / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    subprocess.run([str(python), "-m", "pip", "install", "-r", str(root / "requirements.txt")], check=True)
    env = {**os.environ, "ATLAS_UPSTREAM_PATH": str(upstream)}
    subprocess.run([str(python), "-m", "unittest", "discover", "-s", "tests", "-v"],
                   cwd=root, env=env, check=True)
    subprocess.run([str(python), "atlas_control.py", "demo"], cwd=root, env=env, check=True)
    print("Atlas offline setup verified. No live API or broker connection was made.")
    if args.upstream:
        print("For future commands, keep ATLAS_UPSTREAM_PATH set to your existing checkout.")


if __name__ == "__main__":
    main()
