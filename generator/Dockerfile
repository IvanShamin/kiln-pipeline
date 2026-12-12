FROM python:3.12-slim

# print() сразу в логи, без буферизации
ENV PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY generate.py backfill_legacy.py backfill_bags.py ./

CMD ["python", "generate.py"]
