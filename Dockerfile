FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    AWS_EC2_METADATA_DISABLED=true \
    OMP_NUM_THREADS=2 \
    NUMBA_CACHE_DIR=/data/cache/numba \
    XDG_CACHE_HOME=/data/cache

WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
COPY examples ./examples
RUN --mount=type=secret,id=pip_ca \
    if [ -f /run/secrets/pip_ca ]; then export PIP_CERT=/run/secrets/pip_ca; fi && \
    python -m pip install --no-cache-dir '.[http,simuladores]' && \
    groupadd --gid 10001 qorc && \
    useradd --no-log-init --uid 10001 --gid qorc --create-home qorc && \
    mkdir -p /data/cache && chown -R qorc:qorc /data && chmod -R a+rX /app

USER qorc
EXPOSE 8000 8001
CMD ["q-orc-api"]
