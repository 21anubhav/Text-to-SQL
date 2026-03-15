# config.py
import os
from dotenv import load_dotenv
load_dotenv()

# -- App Service / General Settings --
LOG_LEVEL = os.getenv('LOG_LEVEL', 'INFO').upper()
SECRET_KEY = os.getenv('FLASK_SECRET_KEY', 'a-very-secure-default-key-change-me')
if SECRET_KEY == 'a-very-secure-default-key-change-me':
     print("WARNING: Using default Flask secret key. Set this in your environment.")
APP_PORT = os.getenv('PORT', '8000')
APP_HOST = '0.0.0.0'

# -- Agent Configuration --
MAX_RETRIES = int(os.getenv('MAX_RETRIES', 3))

# -- Ollama Configuration --
OLLAMA_HOST = os.getenv('OLLAMA_HOST', 'https://ollama.com')
OLLAMA_API_KEY = os.getenv('OLLAMA_API_KEY') 
AGENT1_MODEL = os.getenv('AGENT1_MODEL', 'gpt-oss:120b-cloud')
AGENT2_MODEL = os.getenv('AGENT2_MODEL', 'gpt-oss:120b-cloud')
AGENT3_MODEL = os.getenv('AGENT3_MODEL', 'gpt-oss:120b-cloud')

# --- NEW DATABASE CONFIGURATION ---

# This dictionary maps a user-friendly name to its schema file.
# The key (e.g., "classicmodels") will ALSO be used as the database_name.
DATABASE_CONFIGS = {
    "classicmodels": "mysql_schema.sql",
    "ds2_moviedb": "ds2_schema.sql",
    # "pagila_dvd": "pagila_schema.sql"
    # Add more databases here
}

# --- SINGLE Database Connection Settings ---
# These settings will be used for ALL databases.
# The database_name from the dictionary above will be used.
DB_DIALECT = os.getenv('DB_DIALECT', 'mysql').lower()
DB_HOST = os.getenv('DB_HOST', 'localhost')
DB_PORT = os.getenv('DB_PORT', 3306)
DB_USER = os.getenv('DB_USER', 'root')
DB_PASSWORD = os.getenv('DB_PASSWORD', 'supersecretpassword')
DB_USE_SSL = os.getenv('DB_USE_SSL', 'False').lower() in ('true', '1', 't', 'yes')
APP_USERNAME = os.environ.get('APP_USERNAME', 'admin')
APP_PASSWORD = os.environ.get('APP_PASSWORD', 'password#242')

# Use 'filesystem' to store sessions as files (simple, no DB needed)
SESSION_TYPE = 'filesystem'
# Create a folder named 'flask_session' in your project directory
SESSION_FILE_DIR = os.path.join(os.path.abspath(os.path.dirname(__file__)), 'flask_session')
# Don't make sessions permanent
SESSION_PERMANENT = False
# Encrypt the session ID cookie
SESSION_USE_SIGNER = True
# Flask-Session will automatically use your existing SECRET_KEY