"""
Streamlit App: Conversion Opportunity Analyzer (Service Account Version)
Author: Production v3
Date: 2025-10-13
"""

# ==============================
# Imports & Setup
# ==============================
import re
import json
import typing as t
import os
from dataclasses import dataclass, asdict
from datetime import datetime
from typing import List, Dict, Optional
from io import BytesIO

import pandas as pd
import streamlit as st
from bs4 import BeautifulSoup

# ==============================
# Google API Imports
# ==============================
try:
    from google.oauth2 import service_account
    from googleapiclient.discovery import build
    from googleapiclient.errors import HttpError
    GOOGLE_APIS_AVAILABLE = True
except ImportError:
    GOOGLE_APIS_AVAILABLE = False
    HttpError = Exception

# ==============================
# Supabase
# ==============================
from supabase import create_client, Client

# ==============================
# OpenAI
# ==============================
try:
    from openai import OpenAI
except Exception:
    OpenAI = None

# ==============================
# Configuration - SECURE
# ==============================
# Load from Streamlit secrets (NOT hardcoded)
try:
    OPENAI_API_KEY = st.secrets["openai"]["api_key"]
    SUPABASE_URL = st.secrets["supabase"]["url"]
    SUPABASE_KEY = st.secrets["supabase"]["key"]
    TEMPLATE_DOCUMENT_ID = st.secrets["google"]["template_document_id"]
    TARGET_FOLDER_ID = st.secrets["google"]["target_folder_id"]
    SERVICE_ACCOUNT_INFO = st.secrets["google"]["service_account_info"]
    GTM_GUIDES_FOLDER_URL = st.secrets.get("folders", {}).get("gtm_guides_url", "https://drive.google.com/drive/folders/1dhF2BpJNjL6tfV-AJvwAkNtxbrlPvQ5-")
except Exception as e:
    st.error(f"⚠️ Configuration Error: {e}. Please ensure .streamlit/secrets.toml is properly configured.")
    st.stop()

supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

# ==============================
# GOOGLE DOCS CONFIG
# ==============================
SCOPES = [
    'https://www.googleapis.com/auth/documents',
    'https://www.googleapis.com/auth/drive'
]

# ==============================
# Google Docs Generator Class (Service Account Version)
# ==============================
class GoogleDocGenerator:
    def __init__(self, service_account_info: dict, scopes: List[str], template_id: str, target_folder_id: str):
        self.service_account_info = service_account_info
        self.scopes = scopes
        self.template_id = template_id
        self.target_folder_id = target_folder_id
        self.creds = None
        self.docs_service = None
        self.drive_service = None

    def authenticate(self):
        if not GOOGLE_APIS_AVAILABLE:
            return False

        try:
            # Create credentials from service account info
            self.creds = service_account.Credentials.from_service_account_info(
                self.service_account_info,
                scopes=self.scopes
            )
            
            # Build services
            self.docs_service = build('docs', 'v1', credentials=self.creds)
            self.drive_service = build('drive', 'v3', credentials=self.creds)
            return True
        except Exception as e:
            st.error(f"❌ Google authentication failed: {e}")
            return False

    # ... Rest of the GoogleDocGenerator class methods remain the same ...
    # [Copy all the other methods from the original class]

# Initialize with service account
doc_generator = GoogleDocGenerator(
    service_account_info=SERVICE_ACCOUNT_INFO,
    scopes=SCOPES,
    template_id=TEMPLATE_DOCUMENT_ID,
    target_folder_id=TARGET_FOLDER_ID
)

# ... Rest of the code remains the same ...
# [Copy all the remaining code from the original file]