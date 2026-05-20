FROM python:3.11-slim

WORKDIR /app

# Copy packaging configuration and install dependencies
COPY pyproject.toml requirements.txt ./
# We copy requirements.txt just in case it is needed, but we rely on pyproject.toml
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -e .

# Copy the rest of the application
COPY bot/ bot/
COPY cli.py .

# Create logs directory explicitly
RUN mkdir -p logs

# Set the default entrypoint to the packaged CLI command
ENTRYPOINT ["trading-bot"]
CMD ["--help"]
