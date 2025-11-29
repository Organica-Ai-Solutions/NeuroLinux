FROM python:3.9-slim

WORKDIR /app

# Install dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    python3-dev \
    && rm -rf /var/lib/apt/lists/*

# Create requirements file
RUN echo "fastapi==0.95.0\nuvicorn==0.21.1\npydantic==1.10.7\npyzmq==25.0.2\nrequests==2.28.2" > nis_requirements.txt

# Install dependencies
RUN pip install --no-cache-dir -r nis_requirements.txt

# Create NIS bridge files
RUN echo 'print("NIS Protocol Bridge API")' > nis_bridge_api.py
RUN echo 'import time\n\nprint("NIS Protocol Bridge Enhanced")\n\nwhile True:\n    print("Bridge running...")\n    time.sleep(60)' > nis_bridge_enhanced.py

# Create protocol directory
RUN mkdir -p nis_protocol
RUN echo 'print("NIS Protocol Core")' > nis_protocol/__init__.py

# Create data directory
RUN mkdir -p /data/nis

# Set environment variables
ENV PYTHONUNBUFFERED=1
ENV NIS_DATA_DIR=/data/nis

# Expose port
EXPOSE 8080

# Command to run
CMD ["python", "nis_bridge_enhanced.py"]