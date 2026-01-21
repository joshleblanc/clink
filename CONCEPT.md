# Clink Concept

Clink is a tool to run Claude Code within a containerized environment. It allows users to define and execute code snippets in a controlled and isolated manner, ensuring security and consistency across different environments.

## Key Concepts

- uses containerd as the container runtime for managing containers.
- automatically mounts the current working directory into the container, allowing seamless access to local files.
- discovers and sources an entrypoint script named `.clink.sh` if it exists in the current directory.
- launches tmux with two panes: one for interacting with Claude Code and another for interacting with the container shell.
- the first line of the `.clink.sh` script is treated as the label of the Claude Code container, like a shebang, so `#! v2-k8s` would use the container `registry.home.holdmyran.ch/tools/clink:v2-k8s`.
- if no `.clink.sh` script is found, Clink defaults to using the `registry.home.holdmyran.ch/tools/clink:latest` container image.
- provides a seamless development experience by integrating with tmux, allowing users to run and test their code in an interactive manner while interacting with Claude Code.
- ensures that the container environment is consistent and reproducible, making it easier to manage dependencies and configurations.
- enhances security by isolating code execution within containers, reducing the risk of affecting the host system.
- provides some access to Claude Code using the `.secrets` folder in the current working directory and environment variables defined in the `.clink.sh` script.
- all packages will be installed in the container environment, so there is no need to install anything at runtime.
- Clink should not require root or sudo privileges to run, as will run as a normal user within a container.
- Clink is designed to be extensible, allowing users to customize their development environment by modifying the `.clink.sh` script and leveraging different container images as needed.
