FROM python:3.15.3-alpine@sha256:b46dfd4fb463bacd6f036b9d3aa7022cd407eefcee67e238ae25d8ce5817b4e3

WORKDIR /app

COPY requirements.txt .
# pip is build-time only; its vendored libs (urllib3, msgpack) carry their own CVEs
RUN pip install --no-cache-dir -r requirements.txt && pip uninstall -y pip setuptools

COPY main.py .

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

CMD ["python", "-u", "main.py"]
