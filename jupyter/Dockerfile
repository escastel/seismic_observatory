# Image of the notebook service (JupyterLab). Build context: the repository root
# (compose.yaml). Contains no token and no credentials: JUPYTER_TOKEN and the
# database settings arrive as environment variables at run time.
# The server listens on 0.0.0.0 inside the container; Compose publishes the
# port as 127.0.0.1:8888:8888, which keeps it off the host network.
FROM python:3.11.10-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_ROOT_USER_ACTION=ignore

COPY jupyter/requirements.txt /tmp/requirements.txt
RUN pip install --only-binary=:all: --requirement /tmp/requirements.txt \
    && rm /tmp/requirements.txt

# Unprivileged runtime user. Unlike the API image it has a home directory:
# JupyterLab writes its configuration and the kernel needs $HOME.
RUN groupadd --system --gid 10001 observatory \
    && useradd --system --uid 10001 --gid observatory --create-home --shell /usr/sbin/nologin observatory \
    && mkdir /notebooks \
    && chown observatory:observatory /notebooks

ENV HOME=/home/observatory

WORKDIR /notebooks
USER observatory
EXPOSE 8888
# Refuses to start without a token: JUPYTER_TOKEN has an empty default in
# compose.yaml, so that the local mode works without it, and an empty token
# would otherwise serve the notebook with no authentication at all.
CMD ["sh", "-c", "if [ -z \"$JUPYTER_TOKEN\" ]; then echo 'jupyter: refusing to start without JUPYTER_TOKEN; set it in .env' >&2; exit 1; fi; exec jupyter lab --ip=0.0.0.0 --port=8888 --no-browser --ServerApp.root_dir=/notebooks --IdentityProvider.token=\"$JUPYTER_TOKEN\""]
