import os
from flask import Flask, request, jsonify, render_template, send_from_directory, session, redirect, url_for, flash
from flask_session import Session
from functools import wraps
from uuid import uuid4
import logging

# Import your agent's main logic
from main import run_full_pipeline
import config
from db_connector import DBConnector # Import DBConnector
from schema_extractor import fetch_schema # Import the new schema extractor
from schema_parser import get_clean_schema_from_string # Import the string parser

# --- Logging Setup ---
# Use DEBUG level to get more logs
logging.basicConfig(level=logging.DEBUG, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')

# Initialize the Flask application
app = Flask(__name__)
app.logger.setLevel(logging.DEBUG) # Ensure Flask's logger is also in DEBUG

# --- Configure Server-Side Sessions ---
app.config.from_object(config)
if not os.path.exists(config.SESSION_FILE_DIR):
    os.makedirs(config.SESSION_FILE_DIR)
Session(app)
# --- END Session Config ---

# --- Login Required Decorator ---
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('logged_in'):
            # For API requests, return 401 JSON error
            if request.path.startswith('/api/') or request.path.startswith('/get_'):
                app.logger.warning(f"Unauthorized API access attempt to {request.path}")
                return jsonify({"error": "Unauthorized. Please log in."}), 401
            # For page requests, redirect to login
            app.logger.debug(f"User not logged in, redirecting to login page.")
            return redirect(url_for('login', next=request.url))
        return f(*args, **kwargs)
    return decorated_function
# --- END NEW ---

# --- Login Route ---
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        if username == app.config['APP_USERNAME'] and password == app.config['APP_PASSWORD']:
            session['logged_in'] = True
            session['username'] = username
            app.logger.info(f"User '{username}' logged in successfully.")
            return redirect(url_for('index'))
        else:
            app.logger.warning(f"Failed login attempt for user '{username}'.")
            flash('Invalid username or password', 'error')
            return redirect(url_for('login'))
            
    return render_template('login.html')

# --- Logout Route ---
@app.route('/logout')
def logout():
    session.clear()
    app.logger.info("User logged out.")
    return redirect(url_for('login'))

# --- Lock File Check (No changes) ---
LOCK_FILE = "/tmp/model.warming_up"
@app.before_request
def check_for_lock():
    if request.path == '/ask':
        if os.path.exists(LOCK_FILE):
            app.logger.warning("Request to /ask received, but models are still warming up.")
            return jsonify({
                'error': 'The AI models are still warming up. This is a one-time process. Please try again in a few minutes.'
            }), 503

# --- Static Folder Setup (No changes) ---
static_folder = 'static'
if not os.path.exists(static_folder):
    try:
        os.makedirs(static_folder)
        app.logger.info(f"Created static directory at: {static_folder}")
    except OSError as e:
        app.logger.error(f"Failed to create static directory at {static_folder}: {e}", exc_info=True)


# --- PROTECTED: Main Application Route ---
@app.route('/')
@login_required
def index():
    """Renders the main frontend page."""
    try:
        return render_template('index.html')
    except Exception as e:
        app.logger.error(f"Error rendering index.html: {e}", exc_info=True)
        return "An error occurred while loading the page.", 500

# --- UNPROTECTED: Static files (charts, css, etc.) ---
@app.route('/static/<path:filename>')
def static_files(filename):
    return send_from_directory(static_folder, filename)

# --- NEW: Manage Databases Page ---
@app.route('/manage_dbs')
@login_required
def manage_dbs():
    """Renders the database management page."""
    return render_template('manage_dbs.html')

# --- NEW: Test Connection API ---
@app.route('/api/test_connection', methods=['POST'])
@login_required
def api_test_connection():
    """Tests a database connection without saving."""
    app.logger.debug("Received request for /api/test_connection")
    data = request.get_json()
    try:
        # Pass the connection details to the connector
        connector = DBConnector(dynamic_details=data)
        success, message = connector.test_connection()
        
        if success:
            app.logger.info("Connection test successful.")
            return jsonify({"message": message}), 200
        else:
            app.logger.warning(f"Connection test failed: {message}")
            return jsonify({"error": message}), 400
    except Exception as e:
        app.logger.error(f"Test connection failed with exception: {e}", exc_info=True)
        return jsonify({"error": f"Failed to test: {str(e)}"}), 500

# --- UPDATED: Save Connection API (with better logging and the fix) ---
@app.route('/api/save_connection', methods=['POST'])
@login_required
def api_save_connection():
    """Tests, fetches schema, and saves a new DB connection to the session."""
    app.logger.debug("Received request for /api/save_connection")
    data = request.get_json()
    connection_name = data.get('connection_name')

    if not connection_name:
        app.logger.warning("Save connection failed: Connection Name is required.")
        return jsonify({"error": "Connection Name is required."}), 400

    # 1. Test the connection
    try:
        app.logger.info(f"Save Connection (Step 1/4): Testing connection for '{connection_name}'...")
        connector = DBConnector(dynamic_details=data)
        success, message = connector.test_connection()
        if not success:
            app.logger.warning(f"Save connection failed (Step 1/4): Connection test failed: {message}")
            return jsonify({"error": f"Connection failed: {message}"}), 400
        app.logger.info(f"Save Connection (Step 1/4): Connection test OK for '{connection_name}'.")
    except Exception as e:
        app.logger.error(f"Save connection failed (Step 1/4) with exception: {e}", exc_info=True)
        return jsonify({"error": f"Connection object failed: {str(e)}"}), 500

    # 2. Fetch the schema
    try:
        app.logger.info(f"Save Connection (Step 2/4): Fetching schema for '{connection_name}'...")
        raw_schema = fetch_schema(connector)
        app.logger.debug(f"Raw schema received from extractor: {raw_schema[:200]}...") # Log first 200 chars
        
        # --- THIS IS THE FIX ---
        # If fetch_schema returns an error, fail immediately.
        # Do NOT pass the error to the schema parser.
        if raw_schema.startswith("Error:"):
            app.logger.warning(f"Save connection failed (Step 2/4): Schema fetch failed: {raw_schema}")
            return jsonify({"error": raw_schema}), 400
        # --- END OF FIX ---
        app.logger.info(f"Save Connection (Step 2/4): Schema fetched successfully.")
        
        # 3. Clean the schema
        app.logger.info(f"Save Connection (Step 3/4): Cleaning schema...")
        clean_schema = get_clean_schema_from_string(raw_schema)
        
        if clean_schema.startswith("Error:"):
            app.logger.warning(f"Save connection failed (Step 3/4): Schema clean failed: {clean_schema}")
            return jsonify({"error": clean_schema}), 400
        
        app.logger.info(f"Save Connection (Step 3/4): Schema cleaned successfully.")

    except Exception as e:
        app.logger.error(f"Save connection failed (Step 2/3) with exception: {e}", exc_info=True)
        return jsonify({"error": f"Schema processing failed: {str(e)}"}), 500

    # 4. Save to session
    app.logger.info(f"Save Connection (Step 4/4): Saving to session...")
    if 'dynamic_dbs' not in session:
        session['dynamic_dbs'] = {}
    
    session['dynamic_dbs'][connection_name] = {
        'details': data,  # This includes host, user, pass, dialect, etc.
        'schema': clean_schema
    }
    session.modified = True
    app.logger.info(f"✅ User '{session['username']}' saved new DB: {connection_name}")
    
    return jsonify({"message": f"Connection '{connection_name}' saved successfully!"}), 200

# --- NEW: Delete Connection API ---
@app.route('/api/delete_connection', methods=['POST'])
@login_required
def api_delete_connection():
    app.logger.debug("Received request for /api/delete_connection")
    data = request.get_json()
    connection_name = data.get('connection_name')
    
    if 'dynamic_dbs' in session and connection_name in session['dynamic_dbs']:
        del session['dynamic_dbs'][connection_name]
        session.modified = True
        app.logger.info(f"User '{session['username']}' deleted DB: {connection_name}")
        return jsonify({"message": "Connection deleted"}), 200
    else:
        app.logger.warning(f"User '{session['username']}' failed to delete unknown DB: {connection_name}")
        return jsonify({"error": "Connection not found"}), 404

# --- MODIFIED: /get_databases ---
@app.route('/get_databases', methods=['GET'])
@login_required
def get_databases():
    app.logger.debug("Received request for /get_databases")
    all_dbs = []
    
    # 1. Get static DBs from config
    for key in config.DATABASE_CONFIGS.keys():
        dialect = 'unknown'
        if 'mysql' in key or key == 'classicmodels' or key == 'ds2_moviedb':
            dialect = 'mysql'
        elif 'pagila' in key:
            dialect = 'postgresql'
        elif 'sqlserver' in key:
            dialect = 'sqlserver'
        
        all_dbs.append({
            "name": key,
            "type": "static",
            "dialect": dialect
        })

    # 2. Get dynamic DBs from session
    dynamic_dbs = session.get('dynamic_dbs', {})
    for key, info in dynamic_dbs.items():
        all_dbs.append({
            "name": key,
            "type": "dynamic",
            "dialect": info['details'].get('dialect', 'unknown')
        })
        
    # Sort by name
    all_dbs.sort(key=lambda x: x['name'].lower())
    app.logger.debug(f"Returning {len(all_dbs)} databases to frontend.")
    return jsonify(databases=all_dbs)

# --- PROTECTED: API Routes (No changes, just add @login_required) ---
@app.route('/get_history', methods=['GET'])
@login_required
def get_history():
    app.logger.debug("Received request for /get_history")
    chat_history = session.get('chat_history', [])
    return jsonify(history=chat_history)

@app.route('/clear_history', methods=['POST'])
@login_required
def clear_history():
    session.pop('chat_history', None) 
    app.logger.info(f"Chat history cleared for user '{session.get('username')}'.")
    return jsonify({"status": "success", "message": "History cleared."})

@app.route('/ask', methods=['POST'])
@login_required
def ask():
    request_id = str(uuid4())
    app.logger.info(f"Received /ask request [ID: {request_id}] from user '{session.get('username')}'")
    data = request.get_json()

    if not data or 'question' not in data:
        app.logger.warning(f"Bad request received [ID: {request_id}]: No question provided.")
        return jsonify({'error': 'Question not provided'}), 400
    
    user_question = data['question']
    database_key = data.get('database')
    
    if not database_key:
        app.logger.warning(f"Bad request received [ID: {request_id}]: No database selected.")
        return jsonify({'error': 'No database was selected. Please select a database from the dropdown.'}), 400
        
    app.logger.info(f"[ID: {request_id}] User question: '{user_question}' on DB: '{database_key}'")

    try:
        chat_history = session.get('chat_history', [])

        result = run_full_pipeline(
            user_question=user_question,
            database_key=database_key,
            chat_history=chat_history,
            test_id=request_id
        )

        if not isinstance(result, dict):
            app.logger.error(f"[ID: {request_id}] run_full_pipeline returned a non-dict type: {type(result)}. Value: {result}")
            raise TypeError("The agent pipeline returned an unexpected data format.")

        if not result.get("error"):
            chat_history.append({"role": "user", "content": user_question})
            assistant_response = {
                "role": "assistant",
                "content": result.get("final_answer", "An error occurred."),
                "request_id": request_id,
                "database_key": database_key, 
                **result
            }
            chat_history.append(assistant_response)
            session['chat_history'] = chat_history
            app.logger.debug(f"Session size: {len(str(chat_history))} bytes")

        if result.get("chart_path"):
            chart_filename = os.path.basename(result['chart_path'])
            result["chart_path"] = f"/static/{chart_filename}"
            app.logger.info(f"[ID: {request_id}] Chart generated: {result['chart_path']}")

        app.logger.info(f"[ID: {request_id}] Successfully processed question. Sending response.")
        return jsonify(result)

    except Exception as e:
        app.logger.error(f"An unexpected error occurred processing request [ID: {request_id}]: {e}", exc_info=True)
        return jsonify({'error': 'An internal server error occurred. Please check the server logs for details.'}), 500

if __name__ == '__main__':
    # For Development ONLY
    print("Starting Flask development server...")
    print("WARNING: This server is for development only. Use a WSGI server like Waitress or Gunicorn for production.")
    app.run(host=config.APP_HOST, port=config.APP_PORT, debug=False)