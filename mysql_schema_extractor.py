# mysql_schema_extractor.py

import mysql.connector
from mysql.connector import Error
import config

def get_mysql_schema():
    """
    Connects to a MySQL database and extracts the schema (CREATE TABLE statements)
    for all tables in the specified database.
    """
    
    # Use a dictionary to store the CREATE TABLE statement for each table
    create_statements = {}
    db_name = config.DB_NAME

    try:
        print(f"Connecting to MySQL database '{db_name}'...")
        conn = mysql.connector.connect(
            host=config.DB_HOST,
            user=config.DB_USER,
            password=config.DB_PASSWORD,
            database=db_name,
            port=config.DB_PORT
        )
        cursor = conn.cursor(dictionary=True)
        print("✅ Connection successful.")

        # 1. Get all table names
        cursor.execute("SHOW TABLES;")
        tables = [row[f'Tables_in_{db_name}'] for row in cursor.fetchall()]
        print(f"Found {len(tables)} tables: {', '.join(tables)}")

        # 2. For each table, get the CREATE TABLE statement
        for table_name in tables:
            print(f"   - Extracting schema for table: {table_name}")
            cursor.execute(f"SHOW CREATE TABLE {table_name};")
            result = cursor.fetchone()
            # The result from 'SHOW CREATE TABLE' contains the full statement
            create_statement = result['Create Table']
            create_statements[table_name] = create_statement
        
        # 3. Join all statements into a single string
        # The schema_parser.py expects statements to be separated by double newlines
        full_schema_sql = "\n\n".join(create_statements.values())
        
        # 4. Save the schema to the file specified in config
        output_path = config.SCHEMA_FILE_PATH
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write("-- Schema dump for MySQL database '" + db_name + "'\n\n")
            f.write(full_schema_sql)
            
        print(f"\n✅ Schema successfully extracted and saved to '{output_path}'")
        return full_schema_sql

    except Error as e:
        print(f"❌ Error connecting to MySQL or extracting schema: {e}")
        return None
    finally:
        if 'conn' in locals() and conn.is_connected():
            cursor.close()
            conn.close()
            print("MySQL connection closed.")

if __name__ == "__main__":
    print("--- Starting MySQL Schema Extraction ---")
    # Make sure your config.py is set to your MySQL database details before running this.
    if config.DB_DIALECT.lower() != 'mysql':
        print("\n⚠️ WARNING: Your config.py `DB_DIALECT` is not set to 'mysql'.")
        print("This script will still attempt to connect using MySQL credentials,")
        print("but the main application will not work until the dialect is updated there as well.")
    
    get_mysql_schema()
