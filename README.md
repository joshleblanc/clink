# Clink

Clink runs Claude Code within a containerized environment using containerd. It provides a seamless development experience by launching tmux with two panes: one for interacting with Claude Code and another for a shell in the same container.

## Features

- Uses containerd (via `nerdctl`) as the container runtime
- Automatically mounts the current working directory into the container
- Discovers and parses `.clink.sh` for container image selection and environment variables
- Launches tmux with two panes sharing the same container environment
- Proper cleanup of containers on exit (including signal handling)
- Supports custom secrets via `.secrets` directory

## Requirements

- `nerdctl` (containerd CLI)
- `tmux`
- Python 3.10+

## Installation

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

### Session Management

Clink automatically reattaches to existing sessions. If you detach from a session (`Ctrl+B D`) and run `clink` again in the same directory, it will reattach to the running session instead of creating a new one.

```bash
# List all running clink sessions
clink -l
clink --list-sessions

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

# Dry run to see what commands would be executed
clink --dry-run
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

Place sensitive files in a `.secrets` directory in your project root. This directory is mounted read-only at `/workspace/.secrets` inside the container.

```
project/
  .secrets/
    credentials.json
    api-key.txt
  .clink.sh
  src/
  ...
```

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
┌─────────────────────────────────────────────────────────┐
│                      Host System                         │
│  ┌─────────────────────────────────────────────────────┐│
│  │                    Clink (Python)                   ││
│  │  1. Parse .clink.sh                                 ││
│  │  2. Start container (nerdctl run -d)               ││
│  │  3. Create tmux session                             ││
│  │  4. Exec shell + Claude into container             ││
│  │  5. Cleanup on exit                                 ││
│  └─────────────────────────────────────────────────────┘│
│                          │                               │
│                          ▼                               │
│  ┌─────────────────────────────────────────────────────┐│
│  │              Container (containerd)                  ││
│  │  ┌─────────────────┐  ┌─────────────────┐          ││
│  │  │  exec: /bin/bash │  │  exec: claude   │          ││
│  │  └─────────────────┘  └─────────────────┘          ││
│  │                                                     ││
│  │  /workspace (mounted from host CWD)                ││
│  │  /workspace/.secrets (read-only)                   ││
│  └─────────────────────────────────────────────────────┘│
└─────────────────────────────────────────────────────────┘
```

## License

MIT
