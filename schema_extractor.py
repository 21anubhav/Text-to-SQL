import pandas as pd
from db_connector import DBConnector
from typing import Dict, Any
import logging

logger = logging.getLogger(__name__)

def fetch_schema(connector: DBConnector) -> str:
    """
    Main function to fetch schema based on the connector's dialect.
    Returns a string (either a text description or CREATE TABLE statements).
    """
    dialect = connector.dialect_name
    
    try:
        if dialect == 'mysql':
            return _fetch_mysql_schema(connector)
        elif dialect == 'postgresql':
            return _fetch_postgresql_schema(connector)
        elif dialect == 'sqlserver':
            return _fetch_sqlserver_schema(connector)
        else:
            return f"Error: Schema fetching not supported for dialect '{dialect}'."
    except Exception as e:
        logger.error(f"Schema extraction failed for {dialect}: {e}", exc_info=True)
        return f"Error: An exception occurred during schema extraction: {str(e)}"


def _fetch_mysql_schema(connector: DBConnector) -> str:
    """
    Fetches MySQL schema using SHOW TABLES and SHOW CREATE TABLE.
    This is the most reliable way as it gets the exact DDL.
    """
    try:
        conn = connector._get_connection()
        cursor = conn.cursor()
        
        cursor.execute("SHOW TABLES;")
        tables = [row[0] for row in cursor.fetchall()]
        
        # --- THIS IS THE FIX ---
        if not tables:
            cursor.close()
            conn.close()
            logger.warning(f"No tables found in database: {connector.database}")
            return f"Error: No tables were found in the database '{connector.database}'. Please check permissions or the database name."
        # --- END OF FIX ---

        schema_parts = []
        for table_name in tables:
            try:
                cursor.execute(f"SHOW CREATE TABLE `{table_name}`;")
                create_sql = cursor.fetchone()[1]
                schema_parts.append(create_sql + ";")
            except Exception as e:
                logger.warning(f"Could not fetch CREATE TABLE for {table_name}: {e}")
                schema_parts.append(f"-- Error fetching CREATE statement for {table_name}: {e}")
        
        cursor.close()
        conn.close()
        
        # --- SECOND FIX: Handle case where tables exist but 'SHOW CREATE' fails for all ---
        if not schema_parts:
             logger.warning(f"Tables were found in {connector.database}, but 'SHOW CREATE TABLE' failed for all of them. Check user permissions.")
             return f"Error: Tables were found, but schema could not be read. The user '{connector.user}' may not have permission to run 'SHOW CREATE TABLE'."
        # --- END OF SECOND FIX ---

        return "\n\n".join(schema_parts)
    except Exception as e:
        logger.error(f"Error fetching MySQL schema: {e}", exc_info=True)
        return f"Error fetching MySQL schema: {str(e)}"

def _build_text_schema_from_df(df: pd.DataFrame, fkey_df: pd.DataFrame) -> str:
    """Helper to build a text-based schema from DataFrames."""
    schema_parts = []
    tables = df['table_name'].unique()
    
    for table in tables:
        schema_parts.append(f"Table: {table}")
        
        # Columns
        cols_df = df[df['table_name'] == table]
        col_lines = []
        for _, row in cols_df.iterrows():
            col_lines.append(f"  - {row['column_name']} ({row['data_type']})")
        schema_parts.append("Columns:\n" + "\n".join(col_lines))
        
        # Keys
        keys_df = fkey_df[fkey_df['table_name'] == table]
        key_lines = []
        for _, row in keys_df.iterrows():
            if row['key_type'] == 'PRIMARY KEY':
                key_lines.append(f"  Primary Key: ({row['column_name']})")
            elif row['key_type'] == 'FOREIGN KEY':
                key_lines.append(f"  Foreign Key: ({row['column_name']}) REFERENCES {row['foreign_table_name']}({row['foreign_column_name']})")
        
        if key_lines:
            schema_parts.append("Keys:\n" + "\n".join(key_lines))
        
        schema_parts.append("-" * 20)
    
    return "\n\n".join(schema_parts)

def _fetch_postgresql_schema(connector: DBConnector) -> str:
    """
    Fetches PostgreSQL schema from information_schema
    and builds a text-based description.
    """
    # Query for columns
    col_query = """
    SELECT 
        c.table_name, 
        c.column_name, 
        c.data_type
    FROM 
        information_schema.columns c
    JOIN 
        information_schema.tables t ON c.table_name = t.table_name AND c.table_schema = t.table_schema
    WHERE 
        t.table_schema = 'public' AND t.table_type = 'BASE TABLE'
    ORDER BY 
        c.table_name, c.ordinal_position;
    """
    
    # Query for primary and foreign keys
    key_query = """
    SELECT 
        tc.table_name, 
        kcu.column_name, 
        tc.constraint_type AS key_type, 
        ccu.table_name AS foreign_table_name,
        ccu.column_name AS foreign_column_name
    FROM 
        information_schema.table_constraints AS tc 
    JOIN 
        information_schema.key_column_usage AS kcu ON tc.constraint_name = kcu.constraint_name AND tc.table_schema = kcu.table_schema
    LEFT JOIN 
        information_schema.constraint_column_usage AS ccu ON tc.constraint_name = ccu.constraint_name AND tc.table_schema = ccu.table_schema
    WHERE 
        tc.table_schema = 'public' AND tc.constraint_type IN ('PRIMARY KEY', 'FOREIGN KEY')
    ORDER BY
        tc.table_name, tc.constraint_type;
    """
    try:
        df_cols, err_cols = connector.execute_query(col_query)
        df_keys, err_keys = connector.execute_query(key_query)

        if err_cols or err_keys:
            return f"Error fetching Postgres schema: {err_cols or err_keys}"
        
        # --- THIS IS THE FIX ---
        if df_cols is None or df_cols.empty:
            logger.warning(f"No tables found in 'public' schema for database: {connector.database}")
            return f"Error: No tables were found in the 'public' schema of database '{connector.database}'."
        # --- END OF FIX ---

        return _build_text_schema_from_df(df_cols, df_keys)
    except Exception as e:
        logger.error(f"Error fetching Postgres schema: {e}", exc_info=True)
        return f"Error fetching Postgres schema: {str(e)}"

def _fetch_sqlserver_schema(connector: DBConnector) -> str:
    """
    Fetches SQL Server schema from information_schema
    and builds a text-based description.
    """
    # Query for columns
    col_query = """
    SELECT 
        c.TABLE_NAME as table_name, 
        c.COLUMN_NAME as column_name, 
        c.DATA_TYPE as data_type
    FROM 
        INFORMATION_SCHEMA.COLUMNS c
    JOIN 
        INFORMATION_SCHEMA.TABLES t ON c.TABLE_NAME = t.TABLE_NAME AND c.TABLE_SCHEMA = t.TABLE_SCHEMA
    WHERE 
        t.TABLE_TYPE = 'BASE TABLE'
    ORDER BY 
        c.TABLE_NAME, c.ORDINAL_POSITION;
    """
    
    # Query for primary and foreign keys
    key_query = """
    SELECT 
        KCU.TABLE_NAME as table_name, 
        KCU.COLUMN_NAME as column_name, 
        TC.CONSTRAINT_TYPE AS key_type,
        KCU2.TABLE_NAME AS foreign_table_name, 
        KCU2.COLUMN_NAME AS foreign_column_name
    FROM 
        INFORMATION_SCHEMA.TABLE_CONSTRAINTS TC
    JOIN 
        INFORMATION_SCHEMA.KEY_COLUMN_USAGE KCU ON TC.CONSTRAINT_NAME = KCU.CONSTRAINT_NAME
    LEFT JOIN 
        INFORMATION_SCHEMA.REFERENTIAL_CONSTRAINTS RC ON TC.CONSTRAINT_NAME = RC.CONSTRAINT_NAME
    LEFT JOIN 
        INFORMATION_SCHEMA.KEY_COLUMN_USAGE KCU2 ON RC.UNIQUE_CONSTRAINT_NAME = KCU2.CONSTRAINT_NAME
    WHERE
        TC.CONSTRAINT_TYPE IN ('PRIMARY KEY', 'FOREIGN KEY')
    ORDER BY
        KCU.TABLE_NAME, TC.CONSTRAINT_TYPE;
    """
    try:
        df_cols, err_cols = connector.execute_query(col_query)
        df_keys, err_keys = connector.execute_query(key_query)

        if err_cols or err_keys:
            return f"Error fetching SQL Server schema: {err_cols or err_keys}"

        # --- THIS IS THE FIX ---
        if df_cols is None or df_cols.empty:
            logger.warning(f"No tables found in database: {connector.database}")
            return f"Error: No tables were found in the database '{connector.database}'."
        # --- END OF FIX ---

        return _build_text_schema_from_df(df_cols, df_keys)
    except Exception as e:
        logger.error(f"Error fetching SQL Server schema: {e}", exc_info=True)
        return f"Error fetching SQL Server schema: {str(e)}"