#!/bin/bash
set -e

# Wait for the MySQL server to be ready
echo "Waiting for MySQL..."
until mysql -u root -p"$MYSQL_ROOT_PASSWORD" -e "SELECT 1;" &> /dev/null; do
    echo "MySQL is not up yet, sleeping 1s..."
    sleep 1
done

echo "MySQL is up - initializing databases..."

# 1. Create the databases
mysql -u root -p"$MYSQL_ROOT_PASSWORD" <<-EOSQL
    CREATE DATABASE IF NOT EXISTS classicmodels;
    CREATE DATABASE IF NOT EXISTS ds2_moviedb;
EOSQL

# 2. Import schema and data for classicmodels
echo "Importing classicmodels schema..."
mysql -u root -p"$MYSQL_ROOT_PASSWORD" classicmodels < /docker-entrypoint-initdb.d/mysql_schema.sql
echo "Importing classicmodels data..."
mysql -u root -p"$MYSQL_ROOT_PASSWORD" classicmodels < /docker-entrypoint-initdb.d/mysql_data.sql

# 3. Import schema and data for ds2_moviedb
echo "Importing ds2_moviedb schema..."
mysql -u root -p"$MYSQL_ROOT_PASSWORD" ds2_moviedb < /docker-entrypoint-initdb.d/ds2_schema.sql
echo "Importing ds2_moviedb data..."
mysql -u root -p"$MYSQL_ROOT_PASSWORD" ds2_moviedb < /docker-entrypoint-initdb.d/ds2_data.sql

echo "Database initialization complete."

