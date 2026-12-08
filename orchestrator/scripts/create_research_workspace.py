"""Create a separate local Git workspace for protected application writes.

Run once before launching the app. Existing workspaces are never overwritten.
The competition archive stays unchanged; no remote is configured or contacted.
"""

from pathlib import Path
import argparse
import shutil
import subprocess


def create_workspace(source: Path, destination: Path) -> None:
    source = source.resolve()
    destination = destination.resolve()
    if destination == source or destination.is_relative_to(source):
        raise ValueError("Workspace must be outside the source archive")
    if destination.exists():
        raise ValueError(f"Workspace already exists: {destination}")
    if not any(
        (source / "config" / name).is_file()
        for name in ["competition.json", "competition.yaml"]
    ):
        raise ValueError(
            "Source must contain the research package and competition configuration"
        )
    # Preserve the user's configured identity; never synthesize an author.
    for setting in ("user.name", "user.email"):
        result = subprocess.run(
            ["git", "config", "--get", setting], capture_output=True, text=True
        )
        if result.returncode or not result.stdout.strip():
            raise ValueError(f"Configure Git {setting} before creating a workspace")
    shutil.copytree(
        source,
        destination,
        ignore=shutil.ignore_patterns(
            ".git",
            ".venv",
            "__pycache__",
            ".pytest_cache",
            "*.egg-info",
            ".state",
            ".env",
            ".DS_Store",
        ),
    )
    initializer = destination / "scripts/initialize_workspace.py"
    if initializer.is_file():
        import importlib.util
        import sys

        sys.path.insert(0, str(destination / "src"))
        spec = importlib.util.spec_from_file_location(
            "initialize_workspace", initializer
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.initialize_workspace(destination)
    for arguments in (
        ["init", "-b", "main"],
        ["add", "--all"],
        ["commit", "-m", "Initialize research workspace"],
    ):
        subprocess.run(["git", *arguments], cwd=destination, check=True)


def main() -> None:
    app = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=app.parent / "research")
    parser.add_argument(
        "--destination", type=Path, default=app / ".state/research-workspace"
    )
    args = parser.parse_args()
    create_workspace(args.source, args.destination)
    print(f"Research workspace: {args.destination}")


if __name__ == "__main__":
    main()
