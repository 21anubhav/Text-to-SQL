import matplotlib
# --- FIX: Set Matplotlib backend *before* importing pyplot ---
# This prevents UserWarning and server restarts in Flask debug mode.
matplotlib.use('Agg')
import matplotlib.pyplot as plt

import json
import pandas as pd
import re
import os
from typing import List # <-- Import List for type hinting
from flask import session # <-- IMPORT FLASK SESSION
import logging # <-- Import logging

# Import our custom modules
import config
from db_connector import DBConnector
from llm_client import invoke_llm
# Import both schema parsing functions
from schema_parser import get_clean_schema, get_clean_schema_from_string

# Get a logger
logger = logging.getLogger(__name__)

# --- Helper function to format chat history ---
def format_history_for_prompt(chat_history: list) -> str:
    if not chat_history:
        return "No previous conversation history."
    
    # Format the history as a simple string
    return "\n".join([f"{msg['role']}: {msg['content']}" for msg in chat_history])

# --- NEW AGENT 0: Language Detector ---
def agent_0_detect_language(user_question: str) -> str:
    """
    Detects the language of the user's question.
    Returns the language name (e.g., "English", "Spanish").
    """
    prompt = f"""
    What language is the following text written in?
    Respond with *only* the name of the language (e.g., "English", "Spanish", "French", "German").
    If it is English, respond "English".
    Do not add any other text or punctuation.

    Text:
    "{user_question}"
    """
    logger.info("--- AGENT 0: Detecting language ---")
    # Use the 'agent1' (general reasoning) model for this task
    language = invoke_llm(prompt, agent_type='agent1', as_json=False).strip().replace(".", "")
    
    # Simple fallback/cleanup
    if not language or len(language) > 25: # If response is weird/long, default to English
        logger.warning(f"⚠️ Agent 0 failed to detect language, defaulting to English. Response: '{language}'")
        return "English"
        
    logger.info(f"✅ Agent 0 detected language: {language}")
    return language

# --- Agent 1: Schema Interpreter ---
def agent_1_get_relevant_tables(user_question: str, full_schema: str, history_string: str, language: str) -> list:
    """
    Identifies the relevant tables from the schema. Returns a list of table names.
    """
    prompt = f"""
    You are a database architect. Your task is to identify ALL necessary tables to answer the user's question from the provided schema, considering the conversation history.

    **Think step-by-step:**
    1.  **Analyze History:** Review the previous conversation for context.
    2.  **Analyze New Question:** Identify the core information mentioned in the *new* user question (which is in {language}).
    3.  **Identify Primary Tables:** Based on both, which tables (from the English schema) contain the core information?
    4.  **Identify Linking Tables:** Examine FOREIGN KEYs or Key descriptions. What intermediate tables are required to connect the primary tables?

    **Context:**
    - The user's question is in: {language}
    - The database schema is in English (it might be `CREATE TABLE` statements or a text description).

    **Conversation History:**
    {history_string}

    **User Question (in {language}):**
    "{user_question}"

    **Full Database Schema (in English):**
    {full_schema}

    **Output:**
    Return a JSON object with a single key "relevant_tables" which is a list of ALL table names required (primary and linking).
    """

    logger.info("--- AGENT 1: Identifying relevant tables ---")
    response_json_str = invoke_llm(prompt, agent_type='agent1', as_json=True)

    try:
        # Attempt to clean potential markdown fences from the JSON string
        cleaned_json_str = re.sub(r"```(?:json)?\s*(.*?)\s*```", r"\1", response_json_str, flags=re.DOTALL).strip()
        relevant_tables_data = json.loads(cleaned_json_str)
        relevant_table_names = relevant_tables_data.get("relevant_tables", [])
        # Ensure table names are strings and handle potential nested lists if LLM messes up
        if isinstance(relevant_table_names, list):
            # Flatten list (handles lists of lists), convert to string, lowercase, deduplicate, sort
            flat_list = []
            for item in relevant_table_names:
                if isinstance(item, list):
                    flat_list.extend([str(sub_item).lower() for sub_item in item if isinstance(sub_item, str)])
                elif isinstance(item, str):
                    flat_list.append(item.lower())
            relevant_table_names = sorted(list(set(flat_list)))
        else:
            relevant_table_names = [] # Invalid format

        logger.info(f"✅ Agent 1 identified tables: {relevant_table_names}")
        return relevant_table_names
    except json.JSONDecodeError as e:
        logger.error(f"❌ Agent 1 failed to parse JSON response. Error: {e}. Response: '{response_json_str}'")
        return []
    except Exception as e:
        logger.error(f"❌ Agent 1 encountered an unexpected error: {e}", exc_info=True)
        return []


# --- AGENT: 1.5 ---
def agent_1_5_generate_plan(user_question: str, schema_subset: str, history_string: str, language: str) -> str:
    """
    Analyzes the user question, history, and schema to create a step-by-step query plan.
    """
    prompt = f"""
    You are a senior data analyst and expert query planner. Your job is to create a step-by-step logical plan for how to answer a user's question.

    **CRITICAL INSTRUCTIONS:**
    1.  **Your output plan MUST be in English**, even if the user question is in another language. This is for the SQL-writing agent.
    2.  Do NOT write any SQL.
    3.  Refer to specific table and column names from the schema (which is in English).
    4.  Use the conversation history for context (e.g., "which of them..." refers to items from the previous answer).

    **Context:**
    - The user's question is in: {language}
    - The database schema is in English.

    **Conversation History:**
    {history_string}

    **User Question (in {language}):**
    "{user_question}"

    **Relevant Database Schema (in English):**
    {schema_subset}

    **Output (in English):**
    Return only the step-by-step plan in English.
    """
    logger.info("--- AGENT 1.5: Generating query plan ---")
    # We use 'agent1' here as requested, for the general reasoning model.
    response_text = invoke_llm(prompt, agent_type='agent1', as_json=False)
    
    if "Error:" in response_text:
        logger.error(f"❌ Agent 1.5 failed to generate a plan: {response_text}")
        return response_text # Pass the error
        
    logger.info(f"✅ Agent 1.5 generated plan.")
    return response_text
# --- End of AGENT 1.5 ---


# --- Helper Agent: Join Discovery ---
def agent_discover_join_logic(schema_subset: str) -> str:
    """
    Analyzes a schema subset (either DDL or text) and returns a natural language
    description of the join logic.
    """
    # Check if this is a text-based schema (from PG/SQL Server extractor)
    if schema_subset.strip().startswith("Table:"):
        prompt = f"""
        You are a database schema analyst. Based ONLY on the provided text-based schema description, describe the join paths between the tables in plain English using their Primary and Foreign Keys.

        **Schema Description:**
        {schema_subset}

        **Example Output Format:**
        - To link table_A and table_C: Join table_A to table_B on A.key = B.key, then join table_B to table_C on B.key2 = C.key2.
        - table_D links to table_E via D.key = E.key.

        Focus ONLY on the connections defined by the Keys. Be concise.
        """
    else: # This is a DDL (CREATE TABLE) schema (from MySQL extractor)
        prompt = f"""
        You are a database schema analyst. Based ONLY on the provided SQL `CREATE TABLE` statements and their `FOREIGN KEY` constraints, describe the join paths between these specific tables in plain English.

        **Schema Subset (DDL):**
        {schema_subset}

        **Example Output Format:**
        - To link table_A and table_C: Join table_A to table_B on A.key = B.key, then join table_B to table_C on B.key2 = C.key2.
        - table_D links to table_E via D.key = E.key.

        Focus ONLY on the connections defined by FOREIGN KEYs in the provided text. Do not infer relationships not explicitly stated.
        Provide the join logic ONLY for the tables present in the schema subset above. Be concise.
        """
    logger.info("--- HELPER AGENT: Discovering join logic ---")
    response = invoke_llm(prompt, agent_type='agent1', as_json=False) # Use general model
    logger.info("✅ Join logic discovered.")
    # Basic cleanup of the response
    return response.replace("```", "").strip()

# --- Agent 2: Query Generator & Self-Corrector ---
def agent_2_generate_and_correct_query(user_question: str, schema_subset: str, db_conn: DBConnector, join_logic: str, plan: str, dialect_name: str, history_string: str, language: str) -> tuple:
    """
    Generates a SQL query and attempts to self-correct it upon failure.
    """
    retries = 0
    current_query = ""
    last_error = ""

    # --- Dialect-Specific Instructions ---
    dialect_hints = ""
    if dialect_name == "mysql":
        dialect_hints = """
**MySQL-Specific Syntax:**
- `CONCAT(str1, ' ', str2)` for string concatenation.
- `YEAR(date_column)`, `MONTH(date_column)` to extract date parts. Use `DATE_FORMAT(date_column, '%Y-%m')` for 'YYYY-MM' format.
- `DATEDIFF(end_date, start_date)` for days between dates.
- `LIMIT N` for top N results.
- Comparisons are generally case-insensitive (use column's collation). Use `BINARY` keyword for case-sensitive compare if needed.
- `RANK() OVER (PARTITION BY ... ORDER BY ...)` for ranking within groups.
"""
    elif dialect_name == "postgresql":
        dialect_hints = """
**PostgreSQL-Specific Syntax:**
- `str1 || ' ' || str2` for string concatenation.
- `EXTRACT(YEAR FROM date_column)`, `EXTRACT(MONTH FROM date_column)`. Use `TO_CHAR(date_column, 'YYYY-MM')` for 'YYYY-MM' format.
- `date_end - date_start` gives days between dates. `AGE(end, start)` gives an interval.
- `LIMIT N` for top N results.
- Use `ILIKE` or `LOWER()` for case-insensitive string comparisons.
- `RANK() OVER (PARTITION BY ... ORDER BY ...)` for ranking within groups.
"""
    elif dialect_name == "sqlserver":
        dialect_hints = """
**SQL Server (T-SQL) Specific Syntax:**
- `str1 + ' ' + str2` for string concatenation.
- `YEAR(date_column)`, `MONTH(date_column)`. Use `FORMAT(date_column, 'yyyy-MM')` for 'YYYY-MM' format.
- `DATEDIFF(day, start_date, end_date)` for days between dates.
- `SELECT TOP N ...` for top N results.
- Case sensitivity depends on collation; use `UPPER()` or `LOWER()` for safety.
- `RANK() OVER (PARTITION BY ... ORDER BY ...)` for ranking within groups.
"""
    elif dialect_name == "sqlite":
        dialect_hints = """
**SQLite-Specific Syntax:**
- `str1 || ' ' || str2` for string concatenation.
- `strftime('%Y', date_column)`, `strftime('%m', date_column)`. Use `strftime('%Y-%m', date_column)` for 'YYYY-MM' format.
- `julianday(end_date) - julianday(start_date)` for days between dates.
- `LIMIT N` for top N results.
- `LIKE` is case-insensitive for ASCII by default.
- Window functions like `RANK()` require SQLite 3.25.0+. Assume available.
"""
    elif dialect_name == "oracle":
        dialect_hints = """
**Oracle-Specific Syntax:**
- `str1 || ' ' || str2` for string concatenation.
- `EXTRACT(YEAR FROM date_column)`, `EXTRACT(MONTH FROM date_column)`. Use `TO_CHAR(date_column, 'YYYY-MM')` for 'YYYY-MM' format.
- `date_end - date_start` gives days between dates.
- `FETCH FIRST N ROWS ONLY` (modern) or `ROWNUM <= N` (older) for top N results. Assume modern.
- String comparisons are case-sensitive.
- `RANK() OVER (PARTITION BY ... ORDER BY ...)` for ranking within groups.
"""

    while retries < config.MAX_RETRIES:
        logger.info(f"\n--- AGENT 2: Generating Query (Attempt {retries + 1}/{config.MAX_RETRIES}) ---")

        calculation_logic = "- Calculate sums, averages, counts, etc., based on the user question and the available columns." # Default
        question_lower = user_question.lower()
        schema_lower = schema_subset.lower()
        
        # Simplified logic for dynamic schemas
        if "profit" in question_lower and "products" in schema_lower and ("orderdetails" in schema_lower or "order_details" in schema_lower):
            calculation_logic = "- **Product Profit:** Calculate profit using `SUM((od.priceEach - p.buyPrice) * od.quantityOrdered)`. Requires joining `products` (aliased `p`) and `orderdetails` (aliased `od`)."
        elif ("sale" in question_lower or "spent" in question_lower or "value" in question_lower or "revenue" in question_lower) and "orders" in schema_lower and ("orderdetails" in schema_lower or "order_details" in schema_lower):
            calculation_logic = "- **Total Sale Amount / Order Value:** Calculate using `SUM(od.quantityOrdered * od.priceEach)`. Requires joining `orders` and `orderdetails` (aliased `od`)."
        elif "payment" in question_lower and "payments" in schema_lower:
            calculation_logic = "- **Payment Totals:** Calculate payment totals using `SUM(p.amount)` from the `payments` table (aliased `p`)."


        prompt = f"""
You are an expert {dialect_name} developer. Your task is to write a single, syntactically correct {dialect_name} query to answer the user's question, following all instructions precisely and using conversation context.

**Context:**
- The user's question is in: {language}
- The Logical Plan and Schema are in English.
- Your output *must* be only a SQL query.

**Conversation History:**
{history_string}

**Database Schema (Subset relevant to the question, in English):**
{schema_subset}

**CRITICAL INSTRUCTIONS (You MUST follow these):**

**1. Logical Plan (in English):** You MUST follow this step-by-step logical plan. This is the most important instruction.
{plan}

**2. Join Logic (in English):** Use ONLY the following join paths, which are based on the schema's foreign keys. DO NOT invent joins or skip necessary intermediate tables.
{join_logic}

**3. Calculation Logic (in English):** Apply the following calculation method if relevant to the user question:
{calculation_logic}
    - Pay close attention to table and column names in the schema.

**4. Dialect Syntax:** Adhere strictly to {dialect_name} syntax:
{dialect_hints}

**5. Output:** Output ONLY the raw SQL query. No explanations, no markdown formatting (like ```sql), just the query itself.

**User Question (in {language}):**
"{user_question}"
"""
        if retries > 0:
            prompt += f"""
---
**CORRECTION REQUIRED:** The previous query failed. Analyze the error message below and rewrite the query to fix the specific issue mentioned, while still following ALL the critical instructions above (Logical Plan, Join Logic, History, etc.).
**Failed Query:**
{current_query}
**Error Message:** "{last_error}"
Provide only the corrected, raw SQL query.
"""

        generated_query = invoke_llm(prompt, agent_type='agent2')
        current_query = re.sub(r"^\s*```(?:sql)?\s*|\s*```\s*$", "", generated_query, flags=re.DOTALL).strip().rstrip(';')

        if not current_query:
            logger.warning("❌ Agent 2 produced an empty query.")
            error = "Agent produced an empty query."
            last_error = f"{error} for question: {user_question}"
            retries += 1
            continue


        df, error = db_conn.execute_query(current_query)

        if error is None:
            logger.info("✅ Agent 2 generated a successful query.")
            return current_query, df, None
        else:
            logger.warning(f"⚠️ Query failed. Retrying... Error: {error}")
            last_error = str(error)
            if "Unknown column" in last_error or "invalid identifier" in last_error:
                last_error += " --- HINT: Double-check the column names and table aliases against the provided schema and join logic."
            elif "doesn't exist" in last_error or "not found" in last_error:
                last_error += " --- HINT: Double-check the table names against the provided schema. Remember names might be plural or have underscores."
            elif "syntax error" in last_error:
                last_error += f" --- HINT: Review the basic {dialect_name} syntax for functions, joins, and clauses used."
            retries += 1

    final_error = f"❌ Agent 2 failed to generate a working query after {config.MAX_RETRIES} attempts. Last error: {last_error}"
    logger.error(final_error)
    return current_query, None, final_error


# --- Agent 3: Answer & Chart Synthesizer ---
def agent_3_synthesize_answer_and_chart(user_question: str, query: str, results_df: pd.DataFrame, total_rows: int, history_string: str, language: str, test_id: str = None) -> dict:
    """
    Generates a natural language answer and chart data. Returns a dictionary.
    """
    logger.info("\n--- AGENT 3: Synthesizing Answer and Chart ---")
    sample_size = min(20, len(results_df))
    results_sample = "Could not generate results sample."
    col_info = "Could not retrieve column info."
    column_names = "N/A"

    try:
        results_sample = results_df.head(sample_size).to_string(index=False)
        col_info = "\n".join([f"- `{col}` ({str(dtype)})" for col, dtype in results_df.dtypes.items()])
        column_names = ", ".join(f"`{col}`" for col in results_df.columns)
    except Exception as e:
        logger.warning(f"⚠️ Error preparing results sample for Agent 3: {e}")

    prompt = f"""
    You are a data analyst presenting findings.

    **CRITICAL INSTRUCTION:**
    - You MUST write your "answer" in the same language as the original user question.
    - The detected language is: **{language}**
    - All other JSON keys (chart_title, x_axis, etc.) MUST be in English, based on the English column names.

    **Conversation History:**
    {history_string}

    **IMPORTANT CONTEXT:**
    - The database query returned a total of {total_rows} rows.
    - You are only seeing a SAMPLE of the first {sample_size} rows below.

    **Inputs:**
    Original User Question (in {language}): "{user_question}"
    Executed SQL Query (in English): "{query}"
    Total Rows Returned by Query: {total_rows}
    Column Information (Name and Type, in English):
{col_info}
    Query Results Sample (up to {sample_size} rows, data is language-neutral):
    {results_sample}

    **Instructions:**
    1.  **Use History:** Provide an answer that makes sense in the context of the conversation.
    2.  Provide a clear, friendly, and **direct** answer (in **{language}**) based *strictly* on the Query Results Sample and the Total Rows count.
    3.  **If the user asked "how many" or to "list all" items (or its {language} equivalent), START your {language} answer by stating the Total Rows count.**
    4.  If the result is a single number (e.g., a total count or sum), state it directly in **{language}**.
    5.  If the results are a list (names, products, etc.), present a sample clearly in **{language}**. Use a bulleted list. **Limit the displayed list to the first 10-15 items from the sample**, explicitly stating it's a partial list (e.g., "Here are the first 10...").
    6.  Chart Suitability: A chart is suitable ONLY if the results have one clear categorical/text/date column AND one clear numerical column.

    **Output Format (MUST be valid JSON):**
    Generate a JSON object with the following keys:
    - "answer": (string) The direct answer, written in **{language}**.
    - "chart_possible": (boolean) true if a chart is suitable, otherwise false.
    - "chart_title": (string, required IF chart_possible is true, otherwise null) A concise title **in English**.
    - "chart_type": (string, required IF chart_possible is true, otherwise null) 'bar', 'line', or 'pie'.
    - "x_axis": (string, required IF chart_possible is true, otherwise null) The EXACT **English** column name for the X-axis.
    - "y_axis": (string, required IF chart_possible is true, otherwise null) The EXACT **English** column name for the Y-axis.
    """

    response_json_str = invoke_llm(prompt, agent_type='agent3', as_json=True)
    try:
        cleaned_json_str = re.sub(r"```(?:json)?\s*(.*?)\s*```", r"\1", response_json_str, flags=re.DOTALL).strip()
        analysis = json.loads(cleaned_json_str)

        final_answer = analysis.get("answer", "Agent failed to generate an answer.")
        chart_path = None
        is_chart_possible = analysis.get("chart_possible", False)
        
        full_data_json = results_df.to_json(orient='records')

        if is_chart_possible and analysis.get("x_axis") and analysis.get("y_axis") and analysis.get("chart_title") and analysis.get("chart_type"):
                logger.info("\nChart is possible according to analysis, generating...")
                # Generate unique filename to prevent browser caching issues
                chart_filename = f"chart_{test_id or os.urandom(4).hex()}.png"
                chart_path = create_chart(results_df, analysis, chart_filename) 
                if not chart_path:
                    logger.warning("Chart generation function failed.")
        else:
            if is_chart_possible:
                logger.warning("\nAnalysis indicated chart possible, but required fields are missing or invalid.")
            else:
                logger.info("\nAgent determined a chart is not suitable for this data.")

        return {"final_answer": final_answer, "chart_path": chart_path, "full_data": full_data_json}

    except json.JSONDecodeError as e:
        error_message = f"❌ Agent 3 failed to parse JSON response. Error: {e}. Response: '{response_json_str}'"
        logger.error(error_message)
        answer_match = re.search(r'"answer":\s*"(.*?)"', response_json_str, re.DOTALL)
        fallback_answer = answer_match.group(1).strip().replace('\\n', '\n') if answer_match else "I found the data, but had trouble interpreting the analysis format."
        return {"final_answer": fallback_answer, "chart_path": None, "full_data": None}
    except Exception as e:
        error_message = f"❌ Agent 3 encountered an error during synthesis. Error: {e}"
        logger.error(error_message, exc_info=True)
        return {"final_answer": "I found the data, but encountered an issue during analysis.", "chart_path": None, "full_data": None}


def create_chart(df: pd.DataFrame, analysis: dict, output_filename: str) -> str | None:
    """Generates and saves a chart based on the analysis. Returns the file path or None on failure."""
    try:
        x_col = analysis.get('x_axis')
        y_col = analysis.get('y_axis')
        title = analysis.get('chart_title', 'Generated Chart') # Title is in English
        chart_type = analysis.get('chart_type', 'bar').lower()

        if not x_col or not y_col:
            logger.warning("❌ Chart generation failed: X or Y axis not specified in analysis.")
            return None

        if x_col not in df.columns or y_col not in df.columns:
            logger.warning(f"❌ Chart generation failed: Columns '{x_col}' or '{y_col}' not found in DataFrame. Available columns: {df.columns.tolist()}")
            return None

        plot_df = df.copy()

        try:
            if not pd.api.types.is_numeric_dtype(plot_df[y_col]):
                plot_df[y_col] = pd.to_numeric(plot_df[y_col], errors='coerce')
                original_len = len(plot_df)
                plot_df.dropna(subset=[y_col], inplace=True)
                if len(plot_df) < original_len:
                    logger.warning(f"⚠️ Warning: Dropped {original_len - len(plot_df)} rows from Y-axis column '{y_col}' due to non-numeric values.")
                if plot_df.empty:
                    logger.warning(f"❌ Chart generation failed: Y-axis column '{y_col}' contains no valid numeric data after conversion.")
                    return None
                logger.info(f"ℹ️ Converted Y-axis column '{y_col}' to numeric.")
        except Exception as e:
            logger.error(f"❌ Chart generation failed: Error converting Y-axis column '{y_col}' to numeric. Error: {e}", exc_info=True)
            return None

        try:
            if pd.api.types.is_string_dtype(plot_df[x_col]) or pd.api.types.is_object_dtype(plot_df[x_col]):
                try: plot_df[x_col] = pd.to_datetime(plot_df[x_col], errors='raise')
                except (ValueError, TypeError): plot_df[x_col] = pd.to_datetime(plot_df[x_col], format='%Y-%m', errors='ignore')
                if pd.api.types.is_datetime64_any_dtype(plot_df[x_col]): logger.info(f"ℹ️ Converted X-axis column '{x_col}' to datetime.")

            if not pd.api.types.is_numeric_dtype(plot_df[x_col]) and not pd.api.types.is_datetime64_any_dtype(plot_df[x_col]):
                plot_df[x_col] = plot_df[x_col].astype(str)
                logger.info(f"ℹ️ Converted X-axis column '{x_col}' to string for categorical plotting.")
        except Exception as e:
            logger.warning(f"⚠️ Warning: Error processing X-axis column '{x_col}'. Converting to string. Error: {e}")
            plot_df[x_col] = plot_df[x_col].astype(str)

        plt.figure(figsize=(12, 7))

        try:
            if pd.api.types.is_numeric_dtype(plot_df[x_col]) or pd.api.types.is_datetime64_any_dtype(plot_df[x_col]):
                plot_df = plot_df.sort_values(by=x_col)
                logger.info(f"ℹ️ Sorted data by '{x_col}' for plotting.")
        except Exception as sort_e:
            logger.warning(f"⚠️ Warning: Could not sort X-axis '{x_col}'. Plotting in original order. Error: {sort_e}")

        max_categories_bar = 30
        max_slices_pie = 7
        if chart_type == 'bar' and len(plot_df) > max_categories_bar:
            logger.warning(f"⚠️ Warning: Too many categories ({len(plot_df)}). Displaying top {max_categories_bar} by '{y_col}'.")
            plot_df = plot_df.nlargest(max_categories_bar, y_col).sort_values(by=x_col)
        elif chart_type == 'pie' and len(plot_df) > max_slices_pie:
            logger.warning(f"⚠️ Warning: Too many slices for pie chart ({len(plot_df)}). Grouping smallest into 'Other'.")
            plot_df = plot_df.sort_values(by=y_col, ascending=False)
            df_to_plot = plot_df.head(max_slices_pie - 1)
            other_sum = plot_df.iloc[max_slices_pie - 1:][y_col].sum()
            other_row = pd.DataFrame([{x_col: 'Other', y_col: other_sum}])
            if not df_to_plot.empty:
                plot_df = pd.concat([df_to_plot, other_row], ignore_index=True)
            else: 
                plot_df = other_row if other_sum > 0 else pd.DataFrame(columns=[x_col, y_col]) 


        if chart_type == 'bar':
            bars = plt.bar(plot_df[x_col].astype(str), plot_df[y_col])
            plt.xticks(rotation=45, ha="right", fontsize=9)
        elif chart_type == 'line':
            plt.plot(plot_df[x_col], plot_df[y_col], marker='o', linestyle='-')
            plt.xticks(rotation=45, ha="right", fontsize=9)
        elif chart_type == 'pie':
            if not plot_df.empty: 
                wedges, texts, autotexts = plt.pie(plot_df[y_col], labels=plot_df[x_col], autopct='%1.1f%%', startangle=90, textprops={'fontsize': 9})
                plt.setp(autotexts, size=8, weight="bold", color="white")
            else:
                logger.info("ℹ️ No data to plot for pie chart after grouping small slices.")
                plt.text(0.5, 0.5, 'No data to display', horizontalalignment='center', verticalalignment='center')

        else:
            logger.warning(f"⚠️ Warning: Unsupported chart type '{chart_type}'. Defaulting to bar chart.")
            plt.bar(plot_df[x_col].astype(str), plot_df[y_col])
            plt.xticks(rotation=45, ha="right", fontsize=9)

        plt.title(title, fontsize=14, weight='bold') # Title is in English
        if chart_type != 'pie':
            plt.xlabel(x_col, fontsize=11) # X-axis label is English column name
            plt.ylabel(y_col, fontsize=11) # Y-axis label is English column name
            plt.yticks(fontsize=9)
            plt.grid(axis='y', linestyle='--', alpha=0.6)

        plt.tight_layout()

        static_dir = 'static'
        if not os.path.exists(static_dir):
            os.makedirs(static_dir)
            logger.info(f"Created directory: {static_dir}")

        output_path = os.path.join(static_dir, output_filename)
        plt.savefig(output_path, dpi=100)
        logger.info(f"✅ Chart saved successfully to '{output_path}'")
        plt.close()
        return output_path

    except Exception as e:
        logger.error(f"❌ An critical error occurred during chart generation: {e}", exc_info=True)
        try: plt.close()
        except: pass
        return None

# --- Main Orchestration ---
def run_full_pipeline(user_question: str, database_key: str, chat_history: List[dict], test_id: str = None) -> dict:
    """
    Runs the full pipeline, now handling both static and dynamic databases.
    """
    result = {
        "identified_tables": [], "generated_plan": "", "generated_sql": "", "final_answer": "",
        "chart_path": None, "error": None, "full_data": None, "detected_language": "English"
    }
    
    # --- ADDED: Format chat history for prompts ---
    history_string = format_history_for_prompt(chat_history)
    # --- END ADDITION ---

    try:
        # --- NEW: Detect Language ---
        language = agent_0_detect_language(user_question)
        result["detected_language"] = language # Store it for logging/session
        # --- END NEW ---

        # --- THIS IS THE CORE LOGIC CHANGE ---
        full_schema = None
        db_conn = None

        # 1. Check if it's a DYNAMIC DB from the session
        dynamic_dbs = session.get('dynamic_dbs', {})
        if database_key in dynamic_dbs:
            logger.info(f"Using dynamic database: {database_key}")
            db_info = dynamic_dbs[database_key]
            full_schema = db_info['schema'] # This was fetched and saved
            db_conn = DBConnector(dynamic_details=db_info['details'])
        
        # 2. Check if it's a STATIC DB from config
        elif database_key in config.DATABASE_CONFIGS:
            logger.info(f"Using static database: {database_key}")
            schema_file_path = config.DATABASE_CONFIGS[database_key]
            full_schema = get_clean_schema(schema_file_path) 
            db_conn = DBConnector(database_name=database_key)
        
        # 3. Handle not found
        else:
            error_msg = f"Database configuration '{database_key}' not found. Please add it via 'Manage Databases'."
            logger.error(error_msg)
            result["error"] = error_msg; result["final_answer"] = error_msg
            return result
        # --- END OF CORE LOGIC CHANGE ---

        if not full_schema or full_schema.startswith("Error:"):
            error_msg = full_schema if full_schema else f"Failed to load schema for {database_key}"
            logger.error(error_msg)
            result["error"] = error_msg; result["final_answer"] = error_msg
            return result

        # --- From here, the pipeline runs as normal ---
        
        table_names = agent_1_get_relevant_tables(user_question, full_schema, history_string, language)
        result["identified_tables"] = table_names
        if not table_names:
            err_msg = "Agent 1 failed to identify relevant tables."
            logger.warning(err_msg)
            result["error"] = err_msg; result["final_answer"] = err_msg
            return result

        # --- Schema Subsetting ---
        schema_subset_parts = []
        found_tables = set()
        
        # Check if we're parsing DDL or text
        if full_schema.strip().lower().startswith("create table"):
            logger.debug("Parsing DDL schema subset.")
            schema_parts = re.split(r'\n\s*\n', full_schema) # Split on blank lines
            for part in schema_parts:
                match = re.search(r"CREATE TABLE(?:\s+IF NOT EXISTS)?\s+(?:`?[\w\.]+`?\.)?`?(\w+)`?", part, re.IGNORECASE | re.DOTALL)
                if match:
                    table_name_in_part = match.group(1).lower() 
                    if table_name_in_part in table_names:
                        schema_subset_parts.append(part.strip())
                        found_tables.add(table_name_in_part)
        else: # Text-based schema
            logger.debug("Parsing text-based schema subset.")
            schema_parts = full_schema.split("-" * 20)
            for part in schema_parts:
                part = part.strip()
                match = re.search(r"Table:\s*([\w_]+)", part, re.IGNORECASE)
                if match:
                    table_name_in_part = match.group(1).lower()
                    if table_name_in_part in table_names:
                        schema_subset_parts.append(part)
                        found_tables.add(table_name_in_part)
        
        schema_subset = "\n\n".join(schema_subset_parts)
        missing_tables = set(table_names) - found_tables
        if missing_tables:
            logger.warning(f"⚠️ Warning: Agent 1 tables not found in schema: {missing_tables}")

        if not schema_subset:
            err_msg = "Failed to create schema subset for identified tables."
            logger.error(err_msg)
            result["error"] = err_msg; result["final_answer"] = err_msg
            return result
        # --- End Schema Subsetting ---

        # --- Call Agent 1.5 ---
        plan = agent_1_5_generate_plan(user_question, schema_subset, history_string, language)
        if "Error:" in plan:
            result["error"] = plan; result["final_answer"] = plan
            return result
        result["generated_plan"] = plan
        
        join_logic = agent_discover_join_logic(schema_subset)
        
        # --- Call Agent 2 ---
        # We get the dialect name from the connector we instantiated
        dialect_name = db_conn.dialect_name 
        
        query, results_df, error = agent_2_generate_and_correct_query(
            user_question, 
            schema_subset, 
            db_conn, # Use the db_conn we created
            join_logic, 
            plan, 
            dialect_name,
            history_string,
            language
        )
        result["generated_sql"] = query

        if error:
            result["error"] = str(error); result["final_answer"] = str(error)
            return result

        if results_df is None:
            err_msg = "Query execution failed without a specific error message."
            result["final_answer"] = err_msg; result["error"] = err_msg
            return result

        if results_df.empty:
            result["final_answer"] = "The query ran successfully but returned no results."
            result["full_data"] = "[]" 
            return result

        # --- Call Agent 3 ---
        total_rows = len(results_df) 
        agent_3_result = agent_3_synthesize_answer_and_chart(
            user_question, 
            query, 
            results_df, 
            total_rows, 
            history_string, # Pass the history
            language, # Pass the language
            test_id
        ) 
        result.update(agent_3_result)
        
        # --- AGENT 4 (SUGGESTIONS) WAS REMOVED ---
        
    except Exception as e:
        logger.critical(f"❌ FATAL ERROR in run_full_pipeline: {e}", exc_info=True)
        result["error"] = f"An unexpected error occurred: {e}"
        result["final_answer"] = "An unexpected error occurred. Check server logs."

    if not result.get("final_answer") and not result.get("error"):
        result["final_answer"] = "Processing completed, but failed to generate a final answer."

    return result


if __name__ == "__main__":
    print("This is the main agent logic file. To run the web application, please execute 'python app.py'")