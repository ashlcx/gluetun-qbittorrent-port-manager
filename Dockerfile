FROM python:3.15.3-alpine@sha256:175553738f1ad1983687e70147f7d76a60b7ae3a9adc642666f776f84db07484

WORKDIR /app

COPY requirements.txt .
# pip is build-time only; its vendored libs (urllib3, msgpack) carry their own CVEs
RUN pip install --no-cache-dir -r requirements.txt && pip uninstall -y pip setuptools

COPY main.py .

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

CMD ["python", "-u", "main.py"]
