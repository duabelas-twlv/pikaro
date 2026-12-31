FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && mkdir /data && chown 10001:10001 /data
COPY web web
COPY server.py reports.py analytics.py images.py ./
ENV BIND=0.0.0.0 PORT=8787 PIKARO_DATA=/data PYTHONDONTWRITEBYTECODE=1
USER 10001:10001
EXPOSE 8787
CMD ["python","server.py"]
