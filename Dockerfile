FROM python:3.12-slim-bookworm

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH=/opt/venv/bin:$PATH

WORKDIR /app

COPY vendor /app/vendor
RUN python -m venv /opt/venv && \
    /opt/venv/bin/python -m pip install \
        --disable-pip-version-check \
        --no-cache-dir \
        --no-index \
        --find-links=/app/vendor/wheels \
        --require-hashes \
        --requirement=/app/vendor/requirements.lock

COPY credential_store.py super_run.py super_runctl.py super_setting.py region_delay_universe_neutralization_lib.json /app/
COPY tests /app/tests

RUN /opt/venv/bin/python -m unittest discover -s /app/tests -v && \
    /opt/venv/bin/python /app/super_run.py --dry-run --seed 20260724

RUN groupadd --gid 10001 super-run && \
    useradd --uid 10001 --gid 10001 --no-create-home --shell /usr/sbin/nologin super-run

USER 10001:10001

HEALTHCHECK --interval=60s --timeout=5s --retries=3 \
    CMD ["python", "-c", "import super_run; super_run.load_settings()"]

ENTRYPOINT ["python", "/app/super_run.py"]
CMD ["--dry-run", "--seed", "20260724"]
