FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PORT=8501 DB_PATH=/app/data/vendor.db LLM_ENABLED=false EMAIL_ENABLED=false
WORKDIR /app
COPY requirements.lock ./
RUN pip install --no-cache-dir --require-hashes -r requirements.lock \
    && groupadd --gid 10001 app && useradd --uid 10001 --gid app --create-home app \
    && mkdir -p /app/data && chown app:app /app/data
COPY --chown=app:app app.py demo_inputs.json ./
COPY --chown=app:app vendorguard ./vendorguard
COPY --chown=app:app .streamlit/config.toml ./.streamlit/config.toml
COPY --chown=app:app scripts/start.py scripts/healthcheck.py scripts/demo_registry.py ./scripts/
COPY --chown=app:app tests/fixtures/vendorguard_test_dataset ./tests/fixtures/vendorguard_test_dataset
USER app
EXPOSE 8501
HEALTHCHECK --interval=30s --timeout=6s --start-period=30s --retries=3 CMD ["python", "scripts/healthcheck.py"]
CMD ["python", "scripts/start.py"]
