FROM python:3.12-slim

# Keep container logs immediate and avoid bytecode noise.
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PIP_NO_CACHE_DIR=1

WORKDIR /app

# Ensure HTTPS certificate validation works inside the container.
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Copy only what is needed to install the package.
COPY pyproject.toml README.md LICENSE /app/
COPY src /app/src

# Install PageStack as a package (installs all runtime deps).
RUN pip install .

# Default container command matches local CLI usage.
ENTRYPOINT ["pagestack"]
CMD ["--help"]
