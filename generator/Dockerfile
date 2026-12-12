FROM python:3.12-slim
WORKDIR /app

# 1) сначала ТОЛЬКО список зависимостей (меняется редко)
COPY requirements.txt .
# 2) ставим библиотеки (долго) - этот слой будет кэшироваться
RUN pip install --no-cache-dir -r requirements.txt

# 3) код в самом конце (меняется часто)
COPY generate.py .

CMD ["python", "generate.py"]
