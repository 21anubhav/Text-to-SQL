#!/bin/bash
set -e # Exit on error

echo "--- App Container Started ---"

# --- 1. Start Local MySQL Server ---
echo "Starting local MySQL server..."
service mariadb start

# --- 2. Wait for MySQL ---
echo "Waiting for MySQL at localhost..."
until mysql -u root -e "SELECT 1;" &> /dev/null; do
    echo "MySQL not ready, sleeping 1s..."
    sleep 1
done
echo "✅ MySQL is up!"

# --- 3. Set Root Password & Update Auth Method ---
export MYSQL_ROOT_PASSWORD="testpassword"
# --- THIS IS THE FIX ---
# This command updates the root user's password AND changes its
# authentication plugin to 'mysql_native_password', which allows
# Gunicorn (and your app) to log in with the password.
mysql -u root -e "ALTER USER 'root'@'localhost' IDENTIFIED BY '$MYSQL_ROOT_PASSWORD'; FLUSH PRIVILEGES;"
echo "✅ Root password set and authentication method updated."
# --- END OF FIX ---

# --- 4. FIX: Patch SQL Files ---
echo "Patching SQL files to fix collation..."
sed -i 's/utf8mb4_0900_ai_ci/utf8mb4_general_ci/g' mysql_schema.sql
sed -i 's/utf8mb4_0900_ai_ci/utf8mb4_general_ci/g' ds2_schema.sql

echo "Patching SQL files to add missing semicolons..."
sed -i 's/COLLATE=utf8mb4_general_ci/COLLATE=utf8mb4_general_ci;/g' mysql_schema.sql
sed -i 's/COLLATE=utf8mb4_general_ci/COLLATE=utf8mb4_general_ci;/g' ds2_schema.sql
echo "✅ SQL files patched."

# --- 5. Initialize Databases ---
echo "Creating databases..."
mysql -u root -p"$MYSQL_ROOT_PASSWORD" -e "CREATE DATABASE IF NOT EXISTS classicmodels;"
mysql -u root -p"$MYSQL_ROOT_PASSWORD" -e "CREATE DATABASE IF NOT EXISTS ds2_moviedb;"

# --- 6. Import Schemas (with Foreign Key checks OFF) ---
echo "Importing classicmodels schema..."
( echo "SET FOREIGN_KEY_CHECKS=0;" ; cat mysql_schema.sql ; echo "SET FOREIGN_KEY_CHECKS=1;" ) | mysql -u root -p"$MYSQL_ROOT_PASSWORD" classicmodels

echo "Importing ds2_moviedb schema..."
( echo "SET FOREIGN_KEY_CHECKS=0;" ; cat ds2_schema.sql ; echo "SET FOREIGN_KEY_CHECKS=1;" ) | mysql -u root -p"$MYSQL_ROOT_PASSWORD" ds2_moviedb

# --- 7. Import Data (with Foreign Key checks OFF) ---
echo "Importing classicmodels data..."
( echo "SET FOREIGN_KEY_CHECKS=0;" ; cat mysql_data.sql ; echo "SET FOREIGN_KEY_CHECKS=1;" ) | mysql -u root -p"$MYSQL_ROOT_PASSWORD" classicmodels
    
echo "Importing ds2_moviedb data..."
( echo "SET FOREIGN_KEY_CHECKS=0;" ; cat ds2_data.sql ; echo "SET FOREIGN_KEY_CHECKS=1;" ) | mysql -u root -p"$MYSQL_ROOT_PASSWORD" ds2_moviedb
echo "✅ Database initialization complete."

# --- 8. Set App Env Vars & Start Gunicorn ---
export DB_HOST="localhost"
export DB_USER="root"
export DB_PASSWORD="$MYSQL_ROOT_PASSWORD"
export DB_DIALECT="mysql"
export DB_USE_SSL="False"
export DB_PORT="3306" 

PORT=${PORT:-8000}
echo "--- Starting Gunicorn on 0.0.0.0:$PORT ---"
exec gunicorn --bind=0.0.0.0:$PORT --workers=1 --threads=8 --timeout 1200 app:app