FROM node:20-bookworm

# Enable Unicode
RUN apt-get update && apt-get install -y locales \
    && locale-gen en_US.UTF-8
ENV LANG en_US.UTF-8
ENV LANGUAGE en_US:en
ENV LC_ALL en_US.UTF-8

# Install system dependencies
RUN apt-get update && apt-get install -y \
    # Existing
    git \
    python3 \
    python3-pip \
    python3-venv \
    bash \
    tmux \
    curl \
    # Build tools
    make \
    build-essential \
    # Essential utilities
    jq \
    less \
    openssh-client \
    ca-certificates \
    sudo \
    # Recommended
    vim-tiny \
    ripgrep \
    wget \
    unzip \
    procps \
    htop \
    && rm -rf /var/lib/apt/lists/*

# Install GitHub CLI
RUN curl -fsSL https://cli.github.com/packages/githubcli-archive-keyring.gpg \
        | dd of=/usr/share/keyrings/githubcli-archive-keyring.gpg \
    && echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/githubcli-archive-keyring.gpg] https://cli.github.com/packages stable main" \
        | tee /etc/apt/sources.list.d/github-cli.list > /dev/null \
    && apt-get update \
    && apt-get install -y gh \
    && rm -rf /var/lib/apt/lists/*

# Install Claude Code
RUN npm install -g @anthropic-ai/claude-code

# Create non-root user with sudo access
RUN useradd -m -s /bin/bash clink \
    && echo "clink ALL=(ALL) NOPASSWD:ALL" >> /etc/sudoers.d/clink

# Set up workspace
WORKDIR /workspace
RUN chown clink:clink /workspace

# Switch to non-root user
USER clink

# Disable telemetry and DNS pings
ENV DISABLE_TELEMETRY=1
ENV CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1

CMD ["/bin/bash"]
