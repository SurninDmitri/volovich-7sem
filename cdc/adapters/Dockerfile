FROM python:3.12-slim

WORKDIR /app
COPY cdc/adapters/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY cdc/adapters/adapter.py ./

CMD ["python", "-u", "adapter.py"]
