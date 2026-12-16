FROM python:3.15.3-alpine@sha256:79defbca72fb1a8063ec7d9e3da7d071d90ffffcb6b4672d3f86f49c3bafd161

WORKDIR /app

COPY requirements.txt .
# pip is build-time only; its vendored libs (urllib3, msgpack) carry their own CVEs
RUN pip install --no-cache-dir -r requirements.txt && pip uninstall -y pip setuptools

COPY main.py .

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

CMD ["python", "-u", "main.py"]
