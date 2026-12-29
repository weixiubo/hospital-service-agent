FROM python:3.12-alpine
WORKDIR /app
RUN adduser -D -u 10001 guide && mkdir /app/state && chown guide:guide /app/state
COPY *.py ./
COPY web/ ./web/
COPY data/ ./data/
ENV HOST=0.0.0.0 PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
USER guide
EXPOSE 8016
HEALTHCHECK --interval=5s --timeout=3s --retries=6 CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8016/api/health')"
CMD ["python", "server.py"]
