FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src ./src
COPY deployment/docker-entrypoint.sh ./deployment/docker-entrypoint.sh

# Windows checkouts may use CRLF line endings, which break shell scripts in Linux
RUN sed -i 's/\r$//' ./deployment/docker-entrypoint.sh \
    && chmod +x ./deployment/docker-entrypoint.sh \
    && useradd --create-home appuser \
    && chown -R appuser /app

USER appuser
EXPOSE 5000

ENTRYPOINT ["./deployment/docker-entrypoint.sh"]
