#!/usr/bin/env python3
"""
Clink - Run Claude Code within a containerized environment.

Uses containerd (via nerdctl) to manage containers and tmux for interactive panes.
"""

import argparse
import atexit
import os
import signal
import subprocess
import sys
import shutil
from pathlib import Path

DEFAULT_REGISTRY = "registry.home.holdmyran.ch/tools/clink"
DEFAULT_TAG = "latest"
CLINK_SCRIPT = ".clink.sh"
SECRETS_DIR = ".secrets"

# Global for cleanup
_container_name = None


def parse_args():
    parser = argparse.ArgumentParser(
        description="Run Claude Code in a containerized environment",
        usage="%(prog)s [label] [path] [options]"
    )
    parser.add_argument(
        "label",
        nargs="?",
        default=None,
        help="Container image label/tag (default: latest, or from .clink.sh)"
    )
    parser.add_argument(
        "path",
        nargs="?",
        type=Path,
        default=None,
        help="Working directory to mount (default: current directory)"
    )
    parser.add_argument(
        "-d", "--directory",
        type=Path,
        default=None,
        help="Working directory to mount (alternative to positional path)"
    )
    parser.add_argument(
        "-i", "--image",
        type=str,
        default=None,
        help="Override container image with full image name"
    )
    parser.add_argument(
        "-n", "--name",
        type=str,
        default=None,
        help="Container name (default: clink-<directory-name>)"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print commands without executing"
    )
    args = parser.parse_args()

    # Resolve directory: positional path > -d flag > current directory
    if args.path:
        args.directory = args.path
    elif args.directory is None:
        args.directory = Path.cwd()

    return args


def parse_clink_script(script_path: Path) -> tuple[str | None, list[str]]:
    """
    Parse the .clink.sh script.

    Returns:
        tuple: (container_tag, environment_variables)
        - container_tag: The tag from the shebang line (e.g., 'v2-k8s')
        - environment_variables: List of 'export VAR=value' lines
    """
    if not script_path.exists():
        return None, []

    tag = None
    env_vars = []

    with open(script_path, "r") as f:
        for i, line in enumerate(f):
            line = line.strip()
            if i == 0 and line.startswith("#!"):
                # First line is the tag (shebang-like)
                tag = line[2:].strip()
            elif line.startswith("export "):
                env_vars.append(line)

    return tag, env_vars


def get_container_image(args, work_dir: Path) -> str:
    """Determine the container image to use.

    Priority: -i/--image flag > positional label > .clink.sh > default (latest)
    """
    # Full image override takes highest priority
    if args.image:
        return args.image

    # Positional label argument
    if args.label:
        return f"{DEFAULT_REGISTRY}:{args.label}"

    # Check .clink.sh for tag
    script_path = work_dir / CLINK_SCRIPT
    tag, _ = parse_clink_script(script_path)

    if tag:
        return f"{DEFAULT_REGISTRY}:{tag}"

    return f"{DEFAULT_REGISTRY}:{DEFAULT_TAG}"


def get_environment_vars(work_dir: Path) -> dict[str, str]:
    """Extract environment variables from .clink.sh."""
    script_path = work_dir / CLINK_SCRIPT
    _, env_lines = parse_clink_script(script_path)

    env_vars = {}
    for line in env_lines:
        # Parse 'export VAR=value' or 'export VAR="value"'
        line = line.replace("export ", "", 1)
        if "=" in line:
            key, value = line.split("=", 1)
            # Remove quotes if present
            value = value.strip().strip('"').strip("'")
            env_vars[key.strip()] = value

    return env_vars


def cleanup_container():
    """Stop and remove the container on exit."""
    if _container_name:
        subprocess.run(
            ["nerdctl", "rm", "-f", _container_name],
            capture_output=True,
            stderr=subprocess.DEVNULL
        )


def signal_handler(signum, frame):
    """Handle interrupt signals."""
    cleanup_container()
    sys.exit(0)


def start_container(args, work_dir: Path, container_name: str) -> bool:
    """Start the container in detached mode."""
    image = get_container_image(args, work_dir)
    env_vars = get_environment_vars(work_dir)

    cmd = [
        "nerdctl", "run",
        "-d",  # Detached mode
        "--name", container_name,
        "-w", "/workspace",
        "-v", f"{work_dir.absolute()}:/workspace",
    ]

    # Mount secrets directory if it exists
    secrets_path = work_dir / SECRETS_DIR
    if secrets_path.exists() and secrets_path.is_dir():
        cmd.extend(["-v", f"{secrets_path.absolute()}:/workspace/.secrets:ro"])

    # Add environment variables
    for key, value in env_vars.items():
        cmd.extend(["-e", f"{key}={value}"])

    cmd.extend([image, "sleep", "infinity"])

    result = subprocess.run(cmd, capture_output=True, text=True)
    return result.returncode == 0


def build_exec_command(container_name: str, command: str) -> str:
    """Build an nerdctl exec command string."""
    return f"nerdctl exec -it {container_name} {command}"


def run_tmux_session(container_name: str, work_dir: Path, dry_run: bool = False):
    """
    Create and attach to a tmux session with two panes.

    Pane 0 (left): Container shell
    Pane 1 (right): Claude Code
    """
    session_name = f"clink-{work_dir.name}"

    shell_cmd = build_exec_command(container_name, "/bin/bash")
    claude_cmd = build_exec_command(container_name, "claude")

    commands = [
        # Create new tmux session with first pane running container shell
        ["tmux", "new-session", "-d", "-s", session_name, shell_cmd],
        # Split vertically and run Claude Code in the right pane
        ["tmux", "split-window", "-h", "-t", session_name, claude_cmd],
        # Select the left pane (shell) as active
        ["tmux", "select-pane", "-t", f"{session_name}:0.0"],
        # Attach to the session
        ["tmux", "attach-session", "-t", session_name],
    ]

    for cmd in commands:
        if dry_run:
            print(f"Would run: {' '.join(cmd)}")
        else:
            # For the final attach command, run and wait
            if "attach-session" in cmd:
                subprocess.run(cmd)
            else:
                result = subprocess.run(cmd, capture_output=True, text=True)
                if result.returncode != 0:
                    print(f"Error running {cmd[0]}: {result.stderr}", file=sys.stderr)
                    return False

    return True


def check_dependencies():
    """Check that required tools are available."""
    missing = []

    for tool in ["nerdctl", "tmux"]:
        if not shutil.which(tool):
            missing.append(tool)

    if missing:
        print(f"Error: Missing required tools: {', '.join(missing)}", file=sys.stderr)
        sys.exit(1)


def main():
    global _container_name

    args = parse_args()
    work_dir = args.directory.resolve()

    if not work_dir.exists():
        print(f"Error: Directory does not exist: {work_dir}", file=sys.stderr)
        sys.exit(1)

    if not args.dry_run:
        check_dependencies()

    # Generate container name
    container_name = args.name or f"clink-{work_dir.name}-{os.getpid()}"
    _container_name = container_name

    # Register cleanup handlers
    atexit.register(cleanup_container)
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    # Get the container image for display
    image = get_container_image(args, work_dir)
    print("Starting Clink session...")
    print(f"  Directory: {work_dir}")
    print(f"  Image: {image}")
    print(f"  Container: {container_name}")

    # Check for .clink.sh
    script_path = work_dir / CLINK_SCRIPT
    if script_path.exists():
        print(f"  Config: {script_path}")

    # Check for secrets
    secrets_path = work_dir / SECRETS_DIR
    if secrets_path.exists():
        print(f"  Secrets: {secrets_path}")

    print()

    if args.dry_run:
        print("Dry run mode - showing commands:")
        print(f"Would start container: nerdctl run -d --name {container_name} ...")
        run_tmux_session(container_name, work_dir, dry_run=True)
        print(f"Would cleanup: nerdctl rm -f {container_name}")
        return

    # Start the container
    print("Starting container...")
    if not start_container(args, work_dir, container_name):
        print("Error: Failed to start container", file=sys.stderr)
        sys.exit(1)

    # Run tmux session (blocks until user exits)
    print("Launching tmux session (Ctrl+B D to detach, exit both panes to quit)...")
    print()
    run_tmux_session(container_name, work_dir)

    # Cleanup happens via atexit handler
    print("\nCleaning up container...")


if __name__ == "__main__":
    main()
