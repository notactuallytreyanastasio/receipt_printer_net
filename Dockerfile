FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && mkdir /data && chown 10001:10001 /data
COPY paperpal/ paperpal/
ENV PAPERPAL_DB=/data/relay.sqlite PAPERPAL_BIND=0.0.0.0
USER 10001:10001
CMD ["python","-m","paperpal.relay"]
