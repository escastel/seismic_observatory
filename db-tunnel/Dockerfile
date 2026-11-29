# SSH tunnel to the remote database (compose.remote-db.yaml, service "db-tunnel").
# Build context: the repository root. No secrets in the image: the key and the
# pinned known_hosts are mounted read-only at run time. No port is exposed.
FROM python:3.11.10-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# autossh keeps the tunnel up; postgresql-client provides pg_isready for the
# health check. System package versions are left unpinned on purpose (research R2).
RUN apt-get update \
    && apt-get install --yes --no-install-recommends autossh openssh-client postgresql-client \
    && rm -rf /var/lib/apt/lists/*

# Unprivileged runtime user. Unlike the other images it keeps a home directory
# (owned by it, mode 700) because the entrypoint writes ~/.ssh.
RUN groupadd --system --gid 10001 tunnel \
    && useradd --system --uid 10001 --gid tunnel --create-home --home-dir /home/tunnel --shell /usr/sbin/nologin tunnel \
    && chown tunnel:tunnel /home/tunnel \
    && chmod 700 /home/tunnel

COPY db-tunnel/entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod 755 /usr/local/bin/entrypoint.sh

# Set explicitly: the entrypoint writes $HOME/.ssh, and a container runtime that
# cannot resolve the passwd entry would leave HOME at "/".
ENV HOME=/home/tunnel

USER tunnel
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
