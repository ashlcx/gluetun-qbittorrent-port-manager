FROM python:3.15.3-alpine@sha256:477f92f4be4ed72d2e8847320735632af913a58af741d40fcbff5a7a5ce275cb

WORKDIR /app

COPY requirements.txt .
# pip is build-time only; its vendored libs (urllib3, msgpack) carry their own CVEs
RUN pip install --no-cache-dir -r requirements.txt && pip uninstall -y pip setuptools

COPY main.py .

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

CMD ["python", "-u", "main.py"]
