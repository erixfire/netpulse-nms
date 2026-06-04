FROM python:3.11-slim

WORKDIR /app

# Install system deps for SNMP, nmap, ping
RUN apt-get update && apt-get install -y \
    iputils-ping \
    nmap \
    snmp \
    libsnmp-dev \
    gcc \
    libpq-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]
