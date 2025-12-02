"""
Supabase Client Configuration
"""
import os
from supabase import create_client, Client
from functools import lru_cache
from dotenv import load_dotenv

load_dotenv()

SUPABASE_URL = os.environ.get("SUPABASE_URL")
SUPABASE_ANON_KEY = os.environ.get("SUPABASE_ANON_KEY")
SUPABASE_SERVICE_ROLE_KEY = os.environ.get("SUPABASE_SERVICE_ROLE_KEY")

def _assert_credentials(kind: str) -> None:
    if kind == "anon" and (not SUPABASE_URL or not SUPABASE_ANON_KEY):
        raise RuntimeError("Supabase client credentials are not configured")
    if kind == "service" and (not SUPABASE_URL or not SUPABASE_SERVICE_ROLE_KEY):
        raise RuntimeError("Supabase admin credentials are not configured")


@lru_cache(maxsize=1)
def get_supabase_client() -> Client:
    """Get Supabase client with anon key (for public operations)."""
    _assert_credentials("anon")
    return create_client(SUPABASE_URL, SUPABASE_ANON_KEY)


@lru_cache(maxsize=1)
def get_supabase_admin() -> Client:
    """Get Supabase admin client with service role key (bypasses RLS)."""
    _assert_credentials("service")
    return create_client(SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY)


# Initialize clients when credentials are present.
try:
    supabase = get_supabase_client()
except RuntimeError:
    supabase = None

try:
    supabase_admin = get_supabase_admin()
except RuntimeError:
    supabase_admin = None
