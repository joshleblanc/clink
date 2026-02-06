# Clink

Clink runs Claude Code within a containerized environment. It provides a seamless development experience by launching tmux with two panes: one for interacting with Claude Code and another for a shell in the same container.

## Features

- Supports both **Docker** and **nerdctl** (containerd) runtimes
- Automatically mounts the current working directory into the container
- Discovers and parses `.clink.sh` for container image selection and environment variables
- Launches tmux with two panes sharing the same container environment
- Automatic cleanup of containers on exit (`--rm` flag)
- Supports custom secrets via `.secrets` directory (mounted read-only)
- Persistent home directory per project for tool caches (npm, pip, etc.)
- Automatically mounts Claude Code authentication files for seamless auth
- Configurable container registry via environment variable

## Requirements

### Linux/macOS
- **Either**:
  - `docker` (Docker Engine)
  - `nerdctl` (containerd CLI) with `sudo` access
- `tmux`
- Python 3.10+

### Windows
- Docker Desktop (with WSL2 integration)
- Python 3.10+ (make sure `python3` is in your PATH)
- PowerShell 7+

## Installation

### Linux/macOS (Bash)

```bash
# Clone the repository
git clone https://github.com/ssube/clink.git
cd clink

# Run the installer
./install.sh
```

The installer copies `clink` to `~/.local/bin` and optionally adds it to your PATH.

To install to a different location:
```bash
CLINK_INSTALL_DIR=/usr/local/bin ./install.sh
```

### Windows (PowerShell)

```powershell
# Clone the repository (or download and extract)
git clone https://github.com/ssube/clink.git
cd clink

# Run the installer (no admin required)
.\install.bat

# The installer creates:
#   %USERPROFILE%\.local\bin\
#     clink.cmd    # Launcher 
#     clink.py     # Python core

# Add to PATH manually if prompted:

# Open a new terminal and run:
clink --version
```

**Windows Requirements:**
- Docker Desktop (with WSL2 integration)
- Python 3.10+ (`python3` command available)
- PowerShell 7+

### Verifying Installation

```bash
# Check version
clink --version

# List available images
clink --list-images
```

## Usage

```bash
clink [label] [path] [options]
```

### Quick Start

```bash
# Run with default (latest) image in current directory
clink

# Run with k8s image (includes kubectl, helm, ansible)
clink k8s

# Run with hugo image in a specific directory
clink hugo /path/to/website

# Run with latest image in a specific directory
clink latest /path/to/project
```

### Available Container Images

| Label | Description |
|-------|-------------|
| `latest` | Base image with Git, Python 3, Node.js, tmux, Claude Code |
| `k8s` | Base + kubectl, Helm, Ansible |
| `hugo` | Base + Hugo extended |

### Helpful Commands

```bash
# List available container images
clink --list-images

# Show version
clink -v
clink --version
```

### Advanced Options

```bash
# Use a completely custom image
clink -i my-registry/my-image:tag

# Specify directory with flag (alternative syntax)
clink -d /path/to/project

# Specify a custom container name
clink -n my-container

# Publish container ports (useful for web servers, Hugo, etc.)
clink -p 1313:1313 hugo              # Hugo dev server
clink -p 3000:3000 -p 3001:3001      # Multiple ports
```

### Argument Priority

- **Image**: `-i` flag > positional label > `.clink.sh` > default (`latest`)
- **Directory**: positional path > `-d` flag > current directory

## Configuration

### .clink.sh

Create a `.clink.sh` file in your project directory to configure Clink:

```bash
#! v2-k8s
export ANTHROPIC_API_KEY="your-api-key"
export MY_VAR="some-value"
```

- **First line**: Acts like a shebang - specifies the container image tag. The example above would use `registry.home.holdmyran.ch/tools/clink:v2-k8s`
- **Export statements**: Environment variables to pass to the container

If no `.clink.sh` is found, Clink defaults to `registry.home.holdmyran.ch/tools/clink:latest`.

### Secrets

Place sensitive files in a `.secrets` directory in your project root. This directory is mounted read-only at `.secrets` inside the container (relative to your project directory).

```
project/
  .secrets/
    credentials.json
    api-key.txt
  .clink.sh
  src/
  ...
```

### Persistent Home Directory

Clink creates a persistent home directory for each project at `~/.local/share/clink/<project-name>/`. This directory is mounted as `/home/clink` inside the container, allowing tools like npm, pip, and others to cache data between sessions.

### Claude Code Authentication

Clink automatically mounts your Claude Code authentication files:
- `~/.claude.json` - OAuth session data
- `~/.claude/` - Claude Code settings and configuration

These files are created if they don't exist, ensuring Claude Code authentication persists between container sessions.

## Tmux Session

Clink creates a tmux session with two panes:

```
+------------------+------------------+
|                  |                  |
|   Shell (bash)   |   Claude Code    |
|                  |                  |
+------------------+------------------+
```

### Keyboard Shortcuts

- `Ctrl+B D` - Detach from tmux session (container keeps running)
- `Ctrl+B Left/Right` - Switch between panes
- `Ctrl+B [` - Enter scroll mode (q to exit)
- `exit` in both panes - Closes the session and cleans up the container

## Architecture

```
┌──────────────────────────────────────────────────────────────┐
│                        Host System                           │
│  ┌────────────────────────────────────────────────────────┐  │
│  │                    Clink (Python)                      │  │
│  │  1. Parse .clink.sh for image tag and env vars         │  │
│  │  2. Generate nerdctl run command                       │  │
│  │  3. Output command for shell to eval                   │  │
│  └────────────────────────────────────────────────────────┘  │
│                            │                                 │
│                            ▼                                 │
│  ┌────────────────────────────────────────────────────────┐  │
│  │              Container (containerd via nerdctl)        │  │
│  │  ┌──────────────────────────────────────────────────┐  │  │
│  │  │                 tmux session                     │  │  │
│  │  │  ┌─────────────────┐  ┌─────────────────────┐    │  │  │
│  │  │  │   /bin/bash     │  │   claude (Claude    │    │  │  │
│  │  │  │   (left pane)   │  │   Code, right pane) │    │  │  │
│  │  │  └─────────────────┘  └─────────────────────┘    │  │  │
│  │  └──────────────────────────────────────────────────┘  │  │
│  │                                                        │  │
│  │  Mounts:                                               │  │
│  │  • <project-dir> → <project-dir> (read-write)          │  │
│  │  • ~/.local/share/clink/<name> → /home/clink           │  │
│  │  • ~/.claude.json → /home/clink/.claude.json           │  │
│  │  • ~/.claude/ → /home/clink/.claude/                   │  │
│  │  • .secrets/ → .secrets/ (read-only, if exists)        │  │
│  └────────────────────────────────────────────────────────┘  │
└──────────────────────────────────────────────────────────────┘
```

## License

MIT
