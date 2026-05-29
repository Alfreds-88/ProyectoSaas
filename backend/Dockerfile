FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    build-essential \
    libpq-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Download spaCy model (small Spanish model for NLP parsing)
RUN python -m spacy download es_core_news_sm --quiet || \
    python -m spacy download en_core_web_sm --quiet

# Copy application code
COPY . .

# Run Alembic migrations then start the server
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
