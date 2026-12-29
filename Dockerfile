FROM python:3.12-slim
WORKDIR /app
RUN useradd -M -u 10001 guide && mkdir /app/state && chown guide:guide /app/state
COPY requirements-cpu.txt .
ARG PIP_INDEX_URL=https://pypi.org/simple
RUN pip install --disable-pip-version-check --no-cache-dir --only-binary=:all: -r requirements-cpu.txt
ENV USE_FAISS=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
COPY *.py ./
COPY web/ ./web/
COPY data/ ./data/
COPY tests/*.tsv ./tests/
RUN mkdir /app/evidence && chown guide:guide /app/evidence
ENV HOST=0.0.0.0 PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
USER guide
EXPOSE 8016
HEALTHCHECK --interval=5s --timeout=3s --retries=6 CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8016/api/health')"
CMD ["python", "server.py"]
