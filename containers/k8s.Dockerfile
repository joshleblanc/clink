ARG BASE_IMAGE=registry.home.holdmyran.ch/tools/clink:latest
FROM ${BASE_IMAGE}

USER root

# Install Ansible
RUN pip3 install --break-system-packages ansible ansible-core

# Install kubectl
RUN curl -fsSL https://dl.k8s.io/release/$(curl -fsSL https://dl.k8s.io/release/stable.txt)/bin/linux/amd64/kubectl \
    -o /usr/local/bin/kubectl \
    && chmod +x /usr/local/bin/kubectl

# Install Helm
RUN curl -fsSL https://raw.githubusercontent.com/helm/helm/main/scripts/get-helm-3 | bash

# Switch back to non-root user
USER clink

CMD ["/bin/bash"]
