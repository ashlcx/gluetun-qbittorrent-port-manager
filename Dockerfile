FROM python:3.15.3-alpine@sha256:93eab76ffab2e66f6de1d23462282416ab6f0d99938f18d5f2d2ba4fc3845b23

WORKDIR /app

COPY requirements.txt .
# pip is build-time only; its vendored libs (urllib3, msgpack) carry their own CVEs
RUN pip install --no-cache-dir -r requirements.txt && pip uninstall -y pip setuptools

COPY main.py .

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

CMD ["python", "-u", "main.py"]
