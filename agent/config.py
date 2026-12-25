import os

from dotenv import load_dotenv

load_dotenv()

AOAI_ENDPOINT = os.environ.get("AZURE_OPENAI_ENDPOINT")
AOAI_KEY = os.environ.get("AZURE_OPENAI_API_KEY")
AOAI_VERSION = os.environ.get("AZURE_OPENAI_API_VERSION", "2024-10-21")
EMBED_DEPLOYMENT = os.environ.get("EMBED_DEPLOYMENT", "text-embedding-3-small")
CHAT_DEPLOYMENT = os.environ.get("CHAT_DEPLOYMENT", "gpt-4.1-mini")

DBX_HOST = os.environ.get("DATABRICKS_HOST")
DBX_HTTP_PATH = os.environ.get("DATABRICKS_HTTP_PATH")
DBX_TOKEN = os.environ.get("DATABRICKS_TOKEN")

GOLD_TABLE = "dev.complaints.gold_cc_complaints"

VS_ENDPOINT = "vs-complaints"
VS_INDEX = "dev.complaints.cc_embeddings_index"

BUDGET_TZ = os.environ.get("BUDGET_TZ", "Australia/Sydney")
ALERT_WEBHOOK_URL = os.environ.get("ALERT_WEBHOOK_URL")
DATABASE_URL = os.getenv("DATABASE_URL")

ENTRA_TENANT_ID = os.environ.get("ENTRA_TENANT_ID")
ENTRA_CLIENT_ID = os.environ.get("ENTRA_CLIENT_ID")