# UniLink ML skorlama servisi
FROM python:3.12-slim

WORKDIR /srv

# Önce bağımlılıklar: kod değişince bu katman yeniden kurulmaz
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Servis ve modeller. models/ göreli yolla açıldığı için çalışma dizini /srv olmalı.
COPY ml_service.py .
COPY models/ models/

# Kök kullanıcı olarak çalıştırma
RUN useradd --create-home --uid 10001 mlsvc && chown -R mlsvc:mlsvc /srv
USER mlsvc

EXPOSE 8000

HEALTHCHECK --interval=10s --timeout=3s --start-period=30s --retries=5 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health',timeout=2).status==200 else 1)"

CMD ["python", "-m", "uvicorn", "ml_service:app", "--host", "0.0.0.0", "--port", "8000"]
