# llm_client.py

from langchain_community.chat_models import ChatOllama
from langchain_core.messages import HumanMessage
import config
import re
import logging  # Use logging

# --- Model Initialization ---
llm_general = None
llm_json = None
llm_sql = None

# --- NEW: Headers for cloud authentication ---
# We must pass the API key in the headers
headers = {
    'Authorization': f'Bearer {config.OLLAMA_API_KEY}'
}

try:
    logging.info(f"Initializing Ollama models (pointing to Ollama Cloud: {config.OLLAMA_HOST})...")

    agent1_model_name = config.AGENT1_MODEL or 'gpt-oss:120b-cloud'
    agent2_model_name = config.AGENT2_MODEL or 'gpt-oss:120b-cloud'

    llm_general = ChatOllama(
        base_url=config.OLLAMA_HOST,
        model=agent1_model_name,
        temperature=0,
        headers=headers  # <-- ADD THIS
    )
    
    llm_json = ChatOllama(
        base_url=config.OLLAMA_HOST,
        model=agent1_model_name,
        temperature=0,
        format="json",
        headers=headers  # <-- ADD THIS
    )
    
    llm_sql = ChatOllama(
        base_url=config.OLLAMA_HOST,
        model=agent2_model_name,
        temperature=0,
        headers=headers  # <-- ADD THIS
    )

    logging.info("✅ Ollama Cloud models appear to be initialized.")

except Exception as e:
    logging.error(
        f"❌ Failed to initialize Ollama Cloud models. Ensure OLLAMA_HOST is '{config.OLLAMA_HOST}' and your OLLAMA_API_KEY is set.",
        exc_info=True,
    )

# --- End of Model Initialization ---


def invoke_llm(prompt: str, agent_type: str, as_json: bool = False):
    """
    A unified function to query the appropriate Ollama model based on agent type.
    """
    logging.info(
        f"Invoking LLM for {agent_type} (Model Hint: {'JSON' if as_json else 'General/SQL'})..."
    )

    # Select the correct LLM instance based on agent type and JSON requirement
    if agent_type in ["agent1", "agent3"]:
        llm = llm_json if as_json else llm_general
    elif agent_type == "agent2":
        llm = llm_sql
    else:
        logging.error(f"Invalid agent_type specified: {agent_type}")
        return "Error: Invalid agent_type specified."

    if llm is None:
        logging.error(
            f"LLM instance for {agent_type} (JSON: {as_json}) was not initialized successfully. Check startup logs."
        )
        return "Error: LLM client is not ready. Please check server logs."

    try:
        messages = [HumanMessage(content=prompt)]
        logging.info(f"Sending prompt to {llm.model}...")
        response = llm.invoke(messages)
        
        content = (
            str(response.content).strip()
            if response and hasattr(response, "content")
            else ""
        )

        if agent_type == "agent2":
            # Fix for SQL cleanup
            match = re.search(
                r"```(?:sql)?\s*(.*?)\s*```",
                content,
                re.DOTALL | re.IGNORECASE,
            )
            if match:
                content = match.group(1).strip()
            content = content.strip().rstrip(";")

        if not content:
            logging.warning(
                f"LLM ({llm.model}) returned an empty response for agent {agent_type}."
            )
            return "Error: LLM returned an empty response."

        logging.info(
            f"✅ LLM ({llm.model}) response received successfully for agent {agent_type}."
        )
        return content

    except Exception as e:
        logging.error(
            f"❌ An error occurred while invoking the LLM ({llm.model if llm else 'N/A'}) for agent {agent_type}: {e}",
            exc_info=True,
        )
        return f"Error: Could not get a response from the language model. Please check server logs. Details: {e}"