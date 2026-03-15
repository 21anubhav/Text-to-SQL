import os
import pandas as pd
import config
import logging
from typing import Dict, Any, Optional, Tuple

# Set up logger
logger = logging.getLogger(__name__)

# --- Import drivers with error handling ---
try:
    import psycopg2
    from psycopg2 import OperationalError as PostgresError
except ImportError:
    logger.warning("psycopg2 not found. PostgreSQL will not be available.")
    psycopg2 = None
    PostgresError = Exception # Placeholder

try:
    import pyodbc
except ImportError:
    logger.warning("pyodbc not found. SQL Server will not be available.")
    pyodbc = None

try:
    import mysql.connector
    from mysql.connector import Error as MySQLError
except ImportError:
    logger.warning("mysql-connector-python not found. MySQL will not be available.")
    mysql = None
    MySQLError = Exception # Placeholder
# --- End of driver imports ---


class DBConnector:
    """
    Handles database connections and query execution.
    Can be initialized in two ways:
    1. Static (database_name): Uses a key (e.g., 'classicmodels') to find
       connection details in the environment/config.
    2. Dynamic (dynamic_details): Uses a dictionary of connection details
       provided at runtime (e.g., from a user's session).
    """

    def __init__(self, database_name: Optional[str] = None, dynamic_details: Optional[Dict[str, Any]] = None):
        self.connection = None
        self.driver = None
        
        if dynamic_details:
            self._init_dynamic(dynamic_details)
        elif database_name:
            self._init_static(database_name)
        else:
            raise ValueError("DBConnector requires either a 'database_name' or 'dynamic_details'.")

        # Set the dialect name that Agent 2 will use
        self.dialect_name = self.dialect_name or 'sql' # Fallback
        logger.info(f"DBConnector initialized for dialect: {self.dialect_name}")


    def _init_dynamic(self, details: Dict[str, Any]):
        """Initialize connector with dynamic, user-provided details."""
        logger.debug("Initializing DBConnector with dynamic details.")
        self.dialect_name = details.get('dialect', 'unknown').lower()
        self.host = details.get('host')
        self.port = details.get('port')
        self.database = details.get('database_name')
        self.user = details.get('username')
        self.password = details.get('password')
        
        if self.dialect_name == 'sqlserver' and hasattr(config, 'ODBC_DRIVER'):
            self.driver = config.ODBC_DRIVER

    def _init_static(self, database_name: str):
        """Initialize connector with static details from config/env."""
        logger.debug(f"Initializing DBConnector with static key: {database_name}")

        # Static databases (classicmodels, ds2_moviedb) use the
        # global DB_HOST, DB_USER, etc. from config.py (set by start.sh)
        
        if database_name in config.DATABASE_CONFIGS:
            self.dialect_name = config.DB_DIALECT # Should be 'mysql' from start.sh
            self.host = config.DB_HOST
            self.port = config.DB_PORT
            self.database = database_name
            self.user = config.DB_USER
            self.password = config.DB_PASSWORD
            
        else:
            raise ValueError(f"Unknown static database key: {database_name}")

    def _get_connection(self):
        """Creates and returns a new database connection."""
        # Use provided port if available, else default
        port = self.port or (3306 if self.dialect_name == 'mysql' else 5432 if self.dialect_name == 'postgresql' else 1433 if self.dialect_name == 'sqlserver' else None)
        
        logger.debug(f"Attempting to connect to {self.dialect_name} at {self.host}:{port} (DB: {self.database})")
        
        if self.dialect_name == 'mysql':
            if not mysql: raise ImportError("mysql-connector-python library is required.")
            return mysql.connector.connect(
                host=self.host,
                port=int(port),
                user=self.user,
                password=self.password,
                database=self.database
            )
        elif self.dialect_name == 'postgresql':
            if not psycopg2: raise ImportError("psycopg2 library is required.")
            return psycopg2.connect(
                host=self.host,
                port=int(port),
                dbname=self.database,
                user=self.user,
                password=self.password
            )
        elif self.dialect_name == 'sqlserver':
            if not pyodbc: raise ImportError("pyodbc library is required.")
            if not hasattr(self, 'driver') or not self.driver:
                # Fallback to default driver if not in config
                self.driver = '{ODBC Driver 17 for SQL Server}'
                logger.warning(f"ODBC_DRIVER not in config, defaulting to '{self.driver}'")

            # --- THIS IS THE FIX ---
            # Removed the extra curly braces.
            # It's now f'DRIVER={self.driver};...' instead of f'DRIVER={{{self.driver}}};...'
            conn_str = f'DRIVER={self.driver};SERVER={self.host},{port};DATABASE={self.database};UID={self.user};PWD={self.password}'
            # --- END OF FIX ---

            if "sql server" in self.driver.lower() and "azure" not in self.host.lower():
                 conn_str += ';TrustServerCertificate=yes;'
            return pyodbc.connect(conn_str)
        else:
            raise ValueError(f"Unsupported dialect: {self.dialect_name}")

    def test_connection(self) -> Tuple[bool, str]:
        """
        Attempts to connect to the database and run a simple query.
        Returns (success, message).
        """
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT 1")
            cursor.fetchone() # <-- FIX for "Unread result found"
            cursor.close()
            conn.close()
            logger.info("Connection test successful.")
            return True, "Connection successful!"
        except Exception as e:
            logger.warning(f"Connection test failed: {e}")
            return False, f"Connection failed: {str(e)}"

    def execute_query(self, query: str) -> Tuple[Optional[pd.DataFrame], Optional[str]]:
        """
        Executes a query and returns a DataFrame or an error message.
        """
        try:
            conn = self._get_connection()
            logger.info(f"Executing query: {query[:100]}...")
            df = pd.read_sql_query(query, conn)
            conn.close()
            
            # Convert non-serializable types (like datetime)
            for col in df.columns:
                if pd.api.types.is_datetime64_any_dtype(df[col]):
                    df[col] = df[col].astype(str)
                elif pd.api.types.is_timedelta64_dtype(df[col]):
                    df[col] = df[col].astype(str)
            
            logger.info(f"Query successful, {len(df)} rows returned.")
            return df, None
        except Exception as e:
            logger.error(f"Query failed: {e}", exc_info=True)
            return None, f"Query failed: {str(e)}"