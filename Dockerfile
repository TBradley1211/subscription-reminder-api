FROM python:3.9-slim
WORKDIR /app
COPY requirements.txt .
RUN python -m pip install --no-cache-dir --no-compile -r requirements.txt
COPY . .
ENV PORT=8000
CMD ["sh", "/app/entrypoint.sh"]
