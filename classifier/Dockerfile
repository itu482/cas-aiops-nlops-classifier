FROM python:3.11-slim

WORKDIR /app

# Install dependencies (torch CPU-only wheel keeps the image smaller)
COPY requirements.txt .
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu \
 && pip install --no-cache-dir -r requirements.txt

# Bake model weights into the image — dedicated layer so Docker cache
# skips the download on code-only rebuilds
RUN python -c \
    "from transformers import pipeline; \
     pipeline('zero-shot-classification', model='facebook/bart-large-mnli')"

COPY app/ ./app/

EXPOSE 8080

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080"]
