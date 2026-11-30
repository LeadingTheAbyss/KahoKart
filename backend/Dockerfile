FROM python:3.12-slim
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# local Indian-Hindi voice (Piper, ~60 MB); if the download fails the app falls back to the browser voice
RUN mkdir -p data/voices && python -m piper.download_voices hi_IN-rohan-medium --data-dir data/voices || true
COPY app ./app
COPY data/ondc ./data/ondc
COPY data/fixtures ./data/fixtures
ENV BOLO_DB=/data/bolomangao.db
RUN mkdir -p /data
EXPOSE 8000
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
