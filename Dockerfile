# Optional container image for a private deployment. No outbound network access is needed at runtime.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    ENGINE_ENV=production ENGINE_HOST=0.0.0.0 ENGINE_PORT=8085

WORKDIR /srv/engine
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY schemas ./schemas

RUN useradd --system --uid 10001 engine && chown -R engine /srv/engine
USER engine

EXPOSE 8085
# ENGINE_API_KEY must be supplied at runtime (e.g. --env-file); the service refuses to start without it.
# Publish the port only on a private interface, e.g.  docker run -p 10.0.0.5:8085:8085 ...
CMD ["python", "-m", "app"]
