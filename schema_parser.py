import re
import config
import logging

logger = logging.getLogger(__name__)

def get_clean_schema(file_path: str) -> str:
    """
    Reads a .sql file and cleans it.
    """
    try:
        logger.info(f"Parsing schema from file: {file_path}...")
        with open(file_path, 'r', encoding='utf-8') as f:
            full_schema_sql = f.read()
        
        # Call the string parser to do the actual work
        return get_clean_schema_from_string(full_schema_sql)
        
    except FileNotFoundError:
        error_msg = f"❌ Error: Schema file not found at '{file_path}'."
        logger.error(error_msg)
        return error_msg
    except Exception as e:
        error_msg = f"❌ Error: Failed to read schema file: {e}"
        logger.error(error_msg, exc_info=True)
        return error_msg

def get_clean_schema_from_string(sql_string: str) -> str:
    """
    Parses a raw SQL string and extracts only the CREATE TABLE statements
    or a text-based schema.
    """
    try:
        # 1. Check if it's a text-based schema (from PG/SQL Server)
        if sql_string.strip().startswith("Table:"):
            logger.debug("Parsing text-based schema.")
            return sql_string # It's already clean
            
        # 2. It's a DDL (CREATE TABLE) schema. Use the robust split logic.
        logger.debug("Parsing DDL schema string...")
        
        # Split the entire file into blocks separated by double newlines
        # or by semicolons followed by newlines (for multi-statement files)
        statements = re.split(r';\s*?\n|\n\s*?\n', sql_string)
        
        # Filter for the blocks that are actual CREATE TABLE statements
        create_table_statements = [
            s.strip() for s in statements 
            if s.strip().upper().startswith('CREATE TABLE')
        ]

        if not create_table_statements:
            error_msg = f"Error: No `CREATE TABLE` statements or valid schema description found."
            logger.warning(error_msg)
            return error_msg
        
        # Join the found statements.
        clean_schema = "\n\n".join(create_table_statements)
        
        logger.debug(f"✅ Schema parsed successfully. Found {len(create_table_statements)} table definitions.")
        
        return clean_schema
    
    except Exception as e:
        error_msg = f"❌ Error: Failed parsing schema string: {e}"
        logger.error(error_msg, exc_info=True)
        return error_msg

if __name__ == '__main__':
    # This allows you to run this file directly to test it
    if hasattr(config, 'SCHEMA_FILE_PATH'):
        schema = get_clean_schema(config.SCHEMA_FILE_PATH)
        print("\n--- Cleaned Schema ---")
        print(schema)
    else:
        print("Define SCHEMA_FILE_PATH in config.py to test.")