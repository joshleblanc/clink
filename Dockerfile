FROM node:20-bookworm

# Install system dependencies
RUN apt-get update && apt-get install -y \
    git \
    python3 \
    python3-pip \
    python3-venv \
    bash \
    tmux \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install Claude Code
RUN npm install -g @anthropic-ai/claude-code

# Create non-root user
RUN useradd -m -s /bin/bash clink

# Set up workspace
WORKDIR /workspace
RUN chown clink:clink /workspace

# Switch to non-root user
USER clink

# Default command
CMD ["/bin/bash"]
