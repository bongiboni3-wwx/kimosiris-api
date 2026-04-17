# ============================================
# Dockerfile - Kimosiris API Production
# Multi-stage build for optimization
# ============================================

# Stage 1: Builder
FROM python:3.11-slim as builder

LABEL maintainer="Kimosiris Team"
LABEL version="1.0.0"
LABEL description="API Backend Kimosiris - Production"

# Set working directory
WORKDIR /app

# Install system dependencies + Microsoft ODBC Driver 17 for SQL Server (Sage 100)
# Debian 13 (trixie) - utilise la nouvelle méthode GPG (apt-key supprimé)
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    postgresql-client \
    libpq-dev \
    curl \
    gnupg2 \
    ca-certificates \
    unixodbc-dev \
    && mkdir -p /etc/apt/keyrings \
    && curl -fsSL https://packages.microsoft.com/keys/microsoft.asc | gpg --dearmor -o /etc/apt/keyrings/microsoft-prod.gpg \
    && echo "deb [signed-by=/etc/apt/keyrings/microsoft-prod.gpg] https://packages.microsoft.com/debian/12/prod bookworm main" > /etc/apt/sources.list.d/mssql-release.list \
    && apt-get update \
    && ACCEPT_EULA=Y apt-get install -y msodbcsql17 \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# ============================================
# Stage 2: Runtime
FROM python:3.11-slim

WORKDIR /app

# Install runtime dependencies + Microsoft ODBC Driver 17
# Debian 13 (trixie) - utilise la nouvelle méthode GPG (apt-key supprimé)
RUN apt-get update && apt-get install -y \
    postgresql-client \
    libpq5 \
    curl \
    gnupg2 \
    ca-certificates \
    unixodbc \
    && mkdir -p /etc/apt/keyrings \
    && curl -fsSL https://packages.microsoft.com/keys/microsoft.asc | gpg --dearmor -o /etc/apt/keyrings/microsoft-prod.gpg \
    && echo "deb [signed-by=/etc/apt/keyrings/microsoft-prod.gpg] https://packages.microsoft.com/debian/12/prod bookworm main" > /etc/apt/sources.list.d/mssql-release.list \
    && apt-get update \
    && ACCEPT_EULA=Y apt-get install -y msodbcsql17 \
    && rm -rf /var/lib/apt/lists/*

# Copy Python packages from builder
COPY --from=builder /usr/local/lib/python3.11/site-packages /usr/local/lib/python3.11/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

# Create non-root user
RUN useradd -m -u 1000 kimosiris && \
    mkdir -p /app/logs /app/uploads /app/backups && \
    chown -R kimosiris:kimosiris /app

# Copy application code (incluant entrypoint.sh)
COPY --chown=kimosiris:kimosiris . .

# Rendre entrypoint.sh exécutable APRÈS le COPY final
# (sinon COPY écrase les permissions surtout depuis un tar Windows)
# Supprime aussi les CRLF Windows qui cassent bash
RUN sed -i 's/\r$//' /app/entrypoint.sh && chmod +x /app/entrypoint.sh

# Switch to non-root user
USER kimosiris

# Expose port
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=5 \
    CMD curl -f http://localhost:8000/health || exit 1

# Default command
CMD ["/app/entrypoint.sh"]
