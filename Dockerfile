FROM python:3.13-slim
LABEL org.opencontainers.image.title="was-essen-wir" org.opencontainers.image.description="Fragerunde, Gerichte, Einkaufsliste in Home Assistant" org.opencontainers.image.licenses="MIT"
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 DATEN=/data
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app/ .
RUN mkdir -p /data && chown 1000:1000 /data
USER 1000:1000
VOLUME /data
EXPOSE 8000
HEALTHCHECK --interval=60s --timeout=5s --start-period=15s CMD python -c "import urllib.request as u;u.urlopen('http://127.0.0.1:8000/api/import')"
CMD ["uvicorn","main:app","--host","0.0.0.0","--port","8000"]
