# The read-only Delay Radar API as a small container (Cloud Run, Fly.io, anywhere that runs a container).
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt requirements-api.txt ./
RUN pip install --no-cache-dir -r requirements.txt -r requirements-api.txt
COPY config.yaml .
COPY src ./src
COPY models/live.json models/registry.json ./models/
ENV PYTHONPATH=/app/src PORT=8080
# /livez reads nothing, so an outage of the public page cannot make the platform restart a healthy process.
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import os,urllib.request as u; u.urlopen('http://127.0.0.1:%s/livez' % os.environ['PORT'], timeout=4)"
# Without a built warehouse the /daily route answers 503 and says why; everything else reads the public site.
CMD ["sh", "-c", "uvicorn delay_radar.api:app --host 0.0.0.0 --port ${PORT}"]
