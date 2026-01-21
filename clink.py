#!/usr/bin/env python3
"""
Clink - Run Claude Code within a containerized environment.

Uses containerd (via nerdctl) to manage containers and tmux for interactive panes.
"""

import argparse
import os
import subprocess
import sys
import shutil
from pathlib import Path

DEFAULT_REGISTRY = "registry.home.holdmyran.ch/tools/clink"
DEFAULT_TAG = "latest"
CLINK_SCRIPT = ".clink.sh"
SECRETS_DIR = ".secrets"


def parse_args():
    parser = argparse.ArgumentParser(
        description="Run Claude Code in a containerized environment"
    )
    parser.add_argument(
        "-d", "--directory",
        type=Path,
        default=Path.cwd(),
        help="Working directory to mount (default: current directory)"
    )
    parser.add_argument(
        "-i", "--image",
        type=str,
        default=None,
        help="Override container image (ignores .clink.sh)"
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
    return parser.parse_args()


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
    """Determine the container image to use."""
    if args.image:
        return args.image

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


def build_container_command(args, work_dir: Path, container_name: str) -> list[str]:
    """Build the nerdctl run command."""
    image = get_container_image(args, work_dir)
    env_vars = get_environment_vars(work_dir)

    cmd = [
        "nerdctl", "run",
        "--rm",
        "-it",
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

    cmd.append(image)

    return cmd


def build_tmux_session(args, container_name: str, work_dir: Path) -> list[list[str]]:
    """
    Build commands to create a tmux session with two panes.

    Pane 0 (left): Container shell
    Pane 1 (right): Claude Code
    """
    session_name = f"clink-{work_dir.name}"
    image = get_container_image(args, work_dir)
    env_vars = get_environment_vars(work_dir)

    # Build the container run command as a string for tmux
    container_cmd_parts = [
        "nerdctl", "run",
        "--rm", "-it",
        "--name", container_name,
        "-w", "/workspace",
        "-v", f"{work_dir.absolute()}:/workspace",
    ]

    secrets_path = work_dir / SECRETS_DIR
    if secrets_path.exists() and secrets_path.is_dir():
        container_cmd_parts.extend(["-v", f"{secrets_path.absolute()}:/workspace/.secrets:ro"])

    for key, value in env_vars.items():
        container_cmd_parts.extend(["-e", f"{key}={value}"])

    container_cmd_parts.append(image)
    container_cmd_parts.append("/bin/bash")
    container_cmd = " ".join(f'"{p}"' if " " in p else p for p in container_cmd_parts)

    # Claude Code command runs inside the container
    claude_cmd_parts = container_cmd_parts.copy()
    claude_cmd_parts[-1] = "claude"  # Replace /bin/bash with claude
    claude_cmd = " ".join(f'"{p}"' if " " in p else p for p in claude_cmd_parts)

    commands = [
        # Create new tmux session with first pane running container shell
        ["tmux", "new-session", "-d", "-s", session_name, "-c", str(work_dir), container_cmd],
        # Split vertically and run Claude Code in the right pane
        ["tmux", "split-window", "-h", "-t", session_name, claude_cmd],
        # Select the left pane (shell) as active
        ["tmux", "select-pane", "-t", f"{session_name}:0.0"],
        # Attach to the session
        ["tmux", "attach-session", "-t", session_name],
    ]

    return commands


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
    args = parse_args()
    work_dir = args.directory.resolve()

    if not work_dir.exists():
        print(f"Error: Directory does not exist: {work_dir}", file=sys.stderr)
        sys.exit(1)

    if not args.dry_run:
        check_dependencies()

    # Generate container name
    container_name = args.name or f"clink-{work_dir.name}-{os.getpid()}"

    # Get the container image for display
    image = get_container_image(args, work_dir)
    print(f"Starting Clink session...")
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

    # Build and execute tmux commands
    tmux_commands = build_tmux_session(args, container_name, work_dir)

    for cmd in tmux_commands:
        if args.dry_run:
            print(f"Would run: {' '.join(cmd)}")
        else:
            # For the final attach command, use exec to replace this process
            if "attach-session" in cmd:
                os.execvp(cmd[0], cmd)
            else:
                result = subprocess.run(cmd, capture_output=True, text=True)
                if result.returncode != 0:
                    print(f"Error running {cmd[0]}: {result.stderr}", file=sys.stderr)
                    sys.exit(1)


if __name__ == "__main__":
    main()
