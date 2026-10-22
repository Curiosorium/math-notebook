# Build with: docker build -t math-notebook .
FROM node:24-bookworm-slim AS frontend
WORKDIR /build/web
COPY web/package.json web/package-lock.json ./
RUN --mount=type=secret,id=build_ca \
    if [ -f /run/secrets/build_ca ]; then export NODE_EXTRA_CA_CERTS=/run/secrets/build_ca; fi; \
    npm ci --ignore-scripts
COPY web/ ./
RUN npm run build

FROM python:3.12-slim-bookworm
WORKDIR /app
COPY requirements-workbench.txt ./
RUN --mount=type=secret,id=build_ca \
    if [ -f /run/secrets/build_ca ]; then export PIP_CERT=/run/secrets/build_ca; fi; \
    pip install --no-cache-dir -r requirements-workbench.txt
COPY --chown=10001:10001 mathnb/mathnb/ /app/mathnb/mathnb/
COPY --chown=10001:10001 mathnb_marimo/ /app/mathnb_marimo/
COPY --chown=10001:10001 mathnb_web/ /app/mathnb_web/
COPY --chown=10001:10001 demo/ /app/demo/
COPY --from=frontend --chown=10001:10001 /build/web/dist/ /app/web/dist/
RUN useradd --create-home --uid 10001 notebook && mkdir /data && chown notebook:notebook /data
USER notebook
ENV PYTHONPATH=/app/mathnb:/app XDG_CONFIG_HOME=/home/notebook/.config XDG_STATE_HOME=/home/notebook/.local/state
VOLUME /data
EXPOSE 2730
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:2730/api/status',timeout=2)"
ENTRYPOINT ["python", "-m", "mathnb_web.server", "/data", "--host", "0.0.0.0", "--port", "2730"]
