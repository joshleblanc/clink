#!/usr/bin/env python3
"""
Clink - Run Claude Code within a containerized environment.

Supports both nerdctl (containerd) and Docker runtimes.
Output is a container run command to be eval'd by the shell launcher.
"""

import argparse
import os
import platform
import shlex
import shutil
import subprocess
import sys
from pathlib import Path


class StderrVersionAction(argparse.Action):
    """Custom version action that prints to stderr instead of stdout."""
    def __init__(self, option_strings, version=None, dest=argparse.SUPPRESS,
                 default=argparse.SUPPRESS, help="show program's version number and exit"):
        super().__init__(option_strings=option_strings, dest=dest,
                         default=default, nargs=0, help=help)
        self.version = version

    def __call__(self, parser, namespace, values, option_string=None):
        print(self.version, file=sys.stderr)
        parser.exit()


# Registry can be customized via environment variable for self-hosted setups
DEFAULT_REGISTRY = os.environ.get("CLINK_REGISTRY", "ghcr.io/ssube/clink")
DEFAULT_TAG = "latest"
CLINK_SCRIPT = ".clink.sh"
SECRETS_DIR = ".secrets"
VERSION = "1.1.0"

AVAILABLE_IMAGES = {
    "latest": "Base image with Git, Python 3, Node.js, tmux, Claude Code",
    "k8s": "Base + kubectl, Helm, Ansible for Kubernetes/infrastructure",
    "hugo": "Base + Hugo extended for static site generation",
}


def is_windows() -> bool:
    """Detect if the host system is Windows."""
    return platform.system() == "Windows"


def windows_path_to_container(path: Path) -> str:
    """
    Convert a Windows host path to the path used inside the container.

    Docker Desktop on Windows mounts drives as /c, /d, etc.
    Example: C:\\Users\\project -> /c/Users/project
    """
    path_str = str(path.absolute()).replace("\\", "/")
    if len(path_str) > 1 and path_str[1] == ":":
        drive = path_str[0]
        return f"/{drive.lower()}{path_str[2:]}"
    return path_str


def quote_volume_path(path: str) -> str:
    """
    Quote a volume mount path if it contains spaces or special characters.
    Uses single quotes which work in both bash and PowerShell.
    """
    if " " in path or "'" in path or '"' in path:
        # Escape any single quotes and wrap in single quotes
        escaped = path.replace("'", "'\"'\"'")
        return f"'{escaped}'"
    return path


def get_container_runtime() -> tuple[str, str]:
    """
    Detect available container runtime.

    Returns:
        tuple: (command_prefix, runtime_name)
        - command_prefix: The command to run containers (e.g., "docker", "sudo nerdctl")
        - runtime_name: Human-readable name for error messages
    """
    if shutil.which("nerdctl"):
        # Check if we need sudo
        try:
            subprocess.run(["nerdctl", "--version"], check=True, capture_output=True)
            return ("nerdctl", "nerdctl")
        except (subprocess.CalledProcessError, FileNotFoundError):
            pass

        if shutil.which("sudo"):
            return ("sudo nerdctl", "nerdctl")
        else:
            raise RuntimeError(
                "No container runtime found. Install Docker or nerdctl, "
                "and ensure sudo is available if running as non-root."
            )

    if shutil.which("docker"):
        return ("docker", "Docker")

    # Check for nerdctl (containerd CLI)


    raise RuntimeError(
        "No container runtime found. Please install either:\n"
        "  - Docker: https://docs.docker.com/engine/install/\n"
        "  - nerdctl: https://github.com/containerd/nerdctl"
    )


def get_user_ids() -> tuple[int, int]:
    """
    Get the current user's UID and GID.

    Returns tuple of (uid, gid).
    Uses platform-specific methods to work on both POSIX and Windows.
    """
    try:
        return os.getuid(), os.getgid()
    except AttributeError:
        # Windows doesn't have getuid/getgid, default to common values
        # In practice, Docker on Windows runs in VM, so this is rarely hit
        return 1000, 1000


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
        "-p", "--publish",
        action="append",
        default=[],
        metavar="PORT",
        help="Publish container port (e.g., -p 8080:80). Can be specified multiple times."
    )
    parser.add_argument(
        "-v", "--version",
        action=StderrVersionAction,
        version=f"clink {VERSION}"
    )
    parser.add_argument(
        "--list-images",
        action="store_true",
        help="List available container images"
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


def list_images():
    """List available container images to stderr (so it doesn't interfere with eval)."""
    print("Available Clink container images:", file=sys.stderr)
    print("-" * 60, file=sys.stderr)
    for label, desc in AVAILABLE_IMAGES.items():
        print(f"  {label:<10} {desc}", file=sys.stderr)
    print(f"\nRegistry: {DEFAULT_REGISTRY}", file=sys.stderr)


def build_container_command(args, work_dir: Path) -> list[str]:
    """Build the container run command (supports both nerdctl and Docker).

    Uses detected runtime: Docker > nerdctl > error.
    """
    image = get_container_image(args, work_dir)
    env_vars = get_environment_vars(work_dir)
    container_name = args.name or f"clink-{work_dir.name}"
    home_dir = Path.home()
    work_dir_str = str(work_dir.absolute())

    # On Windows, container paths use /c, /d format instead of C:\, D:\
    if is_windows():
        container_work_dir = windows_path_to_container(work_dir)
    else:
        container_work_dir = work_dir_str

    # Get host UID/GID for proper file ownership
    uid, gid = get_user_ids()

    # Detect container runtime
    runtime_cmd, runtime_name = get_container_runtime()

    # Create persistent home directory for this project
    # This allows development tools to write to home (npm, pip, etc.)
    persistent_home = home_dir / ".local" / "share" / "clink" / work_dir.name
    if not persistent_home.exists():
        persistent_home.mkdir(parents=True, mode=0o755)

    # Build command with runtime detection
    # Docker and nerdctl have compatible run commands
    cmd = [
        runtime_cmd, "run",
        "-it",
        "--rm",
        "--name", container_name,
        "--user", f"{uid}:{gid}",
        "-e", "HOME=/home/clink",
        "-w", container_work_dir,
        "-v", f"{quote_volume_path(work_dir_str)}:{container_work_dir}",
    ]

    # Mount persistent home directory (must come before credential mounts)
    # Mount at /home/clink inside the container (same path on all platforms)
    persistent_home_str = str(persistent_home.absolute())
    cmd.extend(["-v", f"{quote_volume_path(persistent_home_str)}:/home/clink"])

    # Mount Claude Code auth and settings to persist authentication
    # ~/.claude.json contains OAuth sessions, ~/.claude/ contains settings
    # Create them if they don't exist so they're mounted and persist between sessions
    claude_json = home_dir / ".claude.json"
    claude_dir = home_dir / ".claude"
    if not claude_json.exists():
        claude_json.touch()
    if not claude_dir.exists():
        claude_dir.mkdir(mode=0o700)
    cmd.extend(["-v", f"{quote_volume_path(str(claude_json))}:/home/clink/.claude.json"])
    cmd.extend(["-v", f"{quote_volume_path(str(claude_dir))}:/home/clink/.claude"])

    # Mount secrets directory if it exists (at .secrets relative to work_dir)
    secrets_path = work_dir / SECRETS_DIR
    if secrets_path.exists() and secrets_path.is_dir():
        secrets_path_str = str(secrets_path.absolute())
        container_secrets = f"{container_work_dir}/.secrets"
        # On Windows, skip :ro mode to avoid Docker parsing issues with Windows paths
        if is_windows():
            cmd.extend(["-v", f"{quote_volume_path(secrets_path_str)}:{container_secrets}"])
        else:
            cmd.extend(["-v", f"{quote_volume_path(secrets_path_str)}:{container_secrets}:ro"])

    # Add port bindings
    for port in args.publish:
        cmd.extend(["-p", port])

    # Add environment variables
    for key, value in env_vars.items():
        cmd.extend(["-e", f"{key}={value}"])

    # Add the image
    cmd.append(image)

    # Entry command: source .clink.sh if exists, then start tmux or direct shell
    # On Windows, tmux is not available, so just run a shell with claude
    clink_script = f"{container_work_dir}/.clink.sh"
    if is_windows():
        # Windows: source .clink.sh if exists, then start bash shell
        # (tmux not available on Windows)
        entry_script = ""
    else:
        # Non-Windows: source .clink.sh if exists, then start tmux with two panes
        # The tmux session will have: left pane = shell, right pane = claude
        entry_script = f"""
if [ -f '{clink_script}' ]; then
    . '{clink_script}'
fi
tmux new-session -d -s clink '/bin/bash' \\; \
    split-window -h 'claude' \\; \
    select-pane -t 0 \\; \
    attach-session -t clink
"""
        cmd.extend(["/bin/bash", "-c", entry_script.strip()])

    return cmd


def main():
    args = parse_args()

    # Handle list command (output to stderr so it doesn't break eval)
    if args.list_images:
        list_images()
        return

    work_dir = args.directory.resolve()

    if not work_dir.exists():
        print(f"echo 'Error: Directory does not exist: {work_dir}'", file=sys.stdout)
        print(f"Error: Directory does not exist: {work_dir}", file=sys.stderr)
        sys.exit(1)

    # Build and print the command for eval
    cmd = build_container_command(args, work_dir)

    # Print info to stderr (visible to user but not captured by eval)
    image = get_container_image(args, work_dir)
    container_name = args.name or f"clink-{work_dir.name}"
    runtime_cmd, runtime_name = get_container_runtime()
    print("Starting Clink session...", file=sys.stderr)
    print(f"  Directory: {work_dir}", file=sys.stderr)
    print(f"  Runtime: {runtime_name}", file=sys.stderr)
    print(f"  Image: {image}", file=sys.stderr)
    print(f"  Container: {container_name}", file=sys.stderr)

    script_path = work_dir / CLINK_SCRIPT
    if script_path.exists():
        print(f"  Config: {script_path}", file=sys.stderr)

    secrets_path = work_dir / SECRETS_DIR
    if secrets_path.exists():
        print(f"  Secrets: {secrets_path}", file=sys.stderr)

    if args.publish:
        print(f"  Ports: {', '.join(args.publish)}", file=sys.stderr)

    print(file=sys.stderr)

    # Print the command to stdout (for eval)
    # Use ' '.join() instead of shlex.join() to avoid broken quoting with newlines
    print(' '.join(cmd))


if __name__ == "__main__":  # pragma: no cover
    main()
