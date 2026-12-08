FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY config.yaml .
COPY src ./src
COPY tests ./tests
COPY dags ./dags
ENV PYTHONPATH=/app/src
# Default: run the test suite. Override the command to run a pipeline step, e.g.
#   docker run --rm -v "$PWD/data:/app/data" -v "$PWD/models:/app/models" delay-radar \
#       python -m delay_radar.quality
CMD ["python", "-m", "pytest", "-q"]
