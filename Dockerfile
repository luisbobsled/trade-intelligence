FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
ENV PYTHONPATH=/app/src PYTHONUNBUFFERED=1

EXPOSE 8501 8000
CMD ["sh", "-c", "python scripts/setup_db.py && streamlit run app/Home.py --server.port 8501 --server.address 0.0.0.0"]
