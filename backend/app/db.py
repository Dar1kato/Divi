import os
from pathlib import Path

from dotenv import load_dotenv
from supabase import Client, create_client

load_dotenv(Path(__file__).resolve().parents[2] / ".env")

url = os.environ["VITE_SUPABASE_URL"]
key = os.environ["VITE_SUPABASE_PUBLISHABLE_KEY"]
supabase: Client = create_client(url, key)