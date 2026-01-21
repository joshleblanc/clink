ARG BASE_IMAGE=registry.home.holdmyran.ch/tools/clink:latest
FROM ${BASE_IMAGE}

USER root

# Install Hugo extended version
RUN HUGO_VERSION=$(curl -fsSL https://api.github.com/repos/gohugoio/hugo/releases/latest | grep '"tag_name"' | sed -E 's/.*"v([^"]+)".*/\1/') \
    && curl -fsSL "https://github.com/gohugoio/hugo/releases/download/v${HUGO_VERSION}/hugo_extended_${HUGO_VERSION}_linux-amd64.deb" -o /tmp/hugo.deb \
    && dpkg -i /tmp/hugo.deb \
    && rm /tmp/hugo.deb

# Switch back to non-root user
USER clink

CMD ["/bin/bash"]
