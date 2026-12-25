FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /workspace/practice03-storage
COPY practice03-storage/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY practice03-storage/*.py practice03-storage/schema.sql practice03-storage/materials-index.json ./
CMD ["python", "load_data.py", "all"]
