FROM python:3.13.7-slim-trixie

RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates tini && \
  rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

ENTRYPOINT ["tini","-g","--"]
CMD ["python", "-u", "main.py"]