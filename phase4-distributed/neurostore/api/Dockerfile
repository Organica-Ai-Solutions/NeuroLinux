FROM python:3.10-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    python3-dev \
    && rm -rf /var/lib/apt/lists/*

# Create requirements.txt
RUN echo "fastapi==0.95.0\nuvicorn==0.21.1\nsqlalchemy==2.0.9\npsycopg2-binary==2.9.6\npydantic==1.10.7\npython-jose==3.3.0\npasslib==1.7.4\npython-multipart==0.0.6\nredis==4.5.4\nrequests==2.28.2" > requirements.txt

RUN pip install --no-cache-dir -r requirements.txt

# Create a basic FastAPI app for NeuroStore
RUN mkdir -p app && \
    echo 'from fastapi import FastAPI\n\napp = FastAPI(title="NeuroStore API")\n\n@app.get("/")\ndef read_root():\n    return {"message": "Welcome to NeuroStore Package Registry"}' > app/main.py

# Create directory for package storage
RUN mkdir -p /var/lib/neurostore/packages

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]