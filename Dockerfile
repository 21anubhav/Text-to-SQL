# Dockerfile
# Use an official Python runtime as a parent image
FROM python:3.13-slim-bookworm

# Set environment variables
ENV DEBIAN_FRONTEND=noninteractive
ENV PYTHONUNBUFFERED=1 

# Install system packages
RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    unixodbc-dev \
    default-mysql-client \
    libexpat1-dev\
    default-mysql-server \
    ca-certificates \
    curl \
    gnupg \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# --- Install Microsoft ODBC Driver for SQL Server ---
RUN curl -fsSL https://packages.microsoft.com/keys/microsoft.asc | gpg --dearmor -o /usr/share/keyrings/microsoft-prod.gpg
RUN curl -fsSL https://packages.microsoft.com/config/debian/12/prod.list > /etc/apt/sources.list.d/mssql-release.list

# --- THIS IS THE FIX ---
# We set ACCEPT_EULA=Y *in the same RUN command* as the install.
# This ensures the environment variable is present.
RUN apt-get update && \
    ACCEPT_EULA=Y apt-get install -y \
    msodbcsql17 \
    mssql-tools18 \
    --no-install-recommends
# --- END OF FIX ---

# Update PATH for mssql-tools
ENV PATH="${PATH}:/opt/mssql-tools18/bin"
# --- End of ODBC Driver Install ---

# Set working directory
WORKDIR /app

# Copy requirements and install Python packages
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# Copy the rest of the application code
COPY . .

# Create the directory for server-side sessions
# RUN mkdir /app/flask_session

# Expose the port Gunicorn will listen on
EXPOSE 8000

# Make start script executable
RUN chmod +x ./start.sh

# Command to run the start script
CMD ["./start.sh"]