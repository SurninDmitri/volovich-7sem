FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /workspace/lab03-hours
COPY lab03-hours/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY lab03-hours/*.py ./
COPY lab03-hours/queries ./queries
COPY practice03-storage/load_data.py /workspace/practice03-storage/load_data.py
USER 10001:10001
CMD ["uvicorn", "api:app", "--host", "0.0.0.0", "--port", "8000"]
