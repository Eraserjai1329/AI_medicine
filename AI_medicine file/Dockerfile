# AI Medicine Availability Finder - web app container
FROM python:3.11-slim

WORKDIR /app

# libpq needed at runtime for psycopg2 (PostgreSQL driver)
RUN apt-get update \
    && apt-get install -y --no-install-recommends libpq5 \
    && rm -rf /var/lib/apt/lists/*

# Install dependencies first (better layer caching)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy the rest of the project
COPY . .

EXPOSE 5000

RUN chmod +x entrypoint.sh
ENTRYPOINT ["./entrypoint.sh"]
