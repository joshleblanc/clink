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

# Make the script executable (already done)
chmod +x clink.py

# Optionally, symlink to your PATH
ln -s $(pwd)/clink.py ~/.local/bin/clink
```

## Usage

```bash
# Run in current directory
./clink.py

# Run in a specific directory
./clink.py -d /path/to/project

# Use a specific container image
./clink.py -i my-registry/my-image:tag

# Specify a custom container name
./clink.py -n my-container

# Dry run to see what commands would be executed
./clink.py --dry-run
```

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
