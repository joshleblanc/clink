# Claude Code Instructions for Clink

This document helps Claude Code configure repositories for use with Clink, a tool that runs Claude Code in containerized environments.

## What is Clink?

Clink launches Claude Code inside a container with a tmux session providing two panes:
- Left pane: Interactive shell
- Right pane: Claude Code

This provides an isolated, reproducible development environment with all necessary tools pre-installed.

## Configuring a Repository for Clink

### 1. Create `.clink.sh`

Create a `.clink.sh` file in the repository root:

```bash
#! <label>
# Optional: Environment variables
export ANTHROPIC_API_KEY="user-provides-this"
export OTHER_VAR="value"
```

The first line specifies the container image label (like a shebang). Available labels:

| Label | Use Case |
|-------|----------|
| `latest` | General development (Git, Python 3, Node.js, Claude Code) |
| `k8s` | Kubernetes/infrastructure projects (adds kubectl, Helm, Ansible) |
| `hugo` | Static websites (adds Hugo extended) |

### 2. Choose the Right Image

Select based on project needs:

- **`latest`** - Default for most projects:
  - Python applications
  - Node.js applications
  - General scripting
  - Projects without special tool requirements

- **`k8s`** - Infrastructure and DevOps:
  - Kubernetes manifests/Helm charts
  - Ansible playbooks
  - Infrastructure as Code
  - Projects needing kubectl or helm

- **`hugo`** - Static site generators:
  - Hugo websites
  - Documentation sites
  - Blogs

### 3. Set Up Secrets (Optional)

For sensitive files that shouldn't be in the repository:

```
project/
├── .clink.sh
├── .secrets/           # Create this directory
│   ├── api-key.txt
│   └── credentials.json
└── ...
```

The `.secrets/` directory is:
- Mounted read-only at `/workspace/.secrets` in the container
- Should be in `.gitignore` (add if not present)

### 4. Update `.gitignore`

Ensure these entries exist:

```gitignore
# Clink secrets
.secrets/
```

Note: `.clink.sh` itself can be committed if it only contains the label and placeholder comments (no actual secrets). If it contains real API keys, add it to `.gitignore` too.

## Example Configurations

### Python Project
```bash
#! latest
# Python development environment
```

### Kubernetes/Helm Project
```bash
#! k8s
# Kubernetes tooling with kubectl, helm, and ansible
```

### Hugo Website
```bash
#! hugo
# Hugo static site generator
```

### Project Needing API Keys
```bash
#! latest
# Uncomment and set your API key:
# export ANTHROPIC_API_KEY="your-key"
# export OPENAI_API_KEY="your-key"
```

## Running Clink

Once configured, users run:

```bash
# From the project directory
clink

# Or specify the path
clink latest /path/to/project

# Or use a different image
clink k8s
```

## Container Environment Details

Inside the container:
- Working directory: `/workspace` (mounted from host project directory)
- Secrets: `/workspace/.secrets` (read-only, if `.secrets/` exists)
- User: `clink` (non-root)
- Shell: `/bin/bash`

Pre-installed tools (base image):
- Git
- Python 3 + pip
- Node.js 20 + npm
- tmux
- curl
- Claude Code CLI

## Checklist for Configuring a New Repository

- [ ] Create `.clink.sh` with appropriate label
- [ ] Add environment variable placeholders if needed
- [ ] Create `.secrets/` directory if sensitive files are needed
- [ ] Verify `.secrets/` is in `.gitignore`
- [ ] Test by running `clink` in the repository
