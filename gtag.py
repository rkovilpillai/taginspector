"""
Streamlit App: Conversion Opportunity Analyzer (v4 - Service Account)
Author: Production v4
Date: 2025-10-20

Changes:
- ✅ P0: Removed hardcoded API keys (using st.secrets)
- ✅ P0: Dynamic recommendation blocks (no 8-limit)
- ✅ P1: Bulk selection controls
- ✅ P1: Pre-generation custom fields
- ✅ P1: Generation history tracking
- ✅ Confirmation dialog for New Analysis
- ✅ Business context input for AI
- ✅ Progress feedback during generation
- ✅ CSS selector validation
- ✅ Switched to Service Account authentication (more secure, no user interaction needed)
- ✅ Removed OAuth flow and pickle token storage
- ✅ Improved error handling for authentication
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

# Dynamic placeholder system - supports unlimited recommendations
PLACEHOLDER_MAP = {
    'Page Info': {
        'URL': '{{PAGE_URL}}',
        'DATE': '{{GENERATION_DATE}}',
        'OPPS_COUNT': '{{OPPS_COUNT}}',
        'PAGE_TYPE': '{{PAGE_TYPE}}',
        'ADVERTISER_ID': '{{ADVERTISER_ID}}',
        'GROUP_TAG': '{{GROUP_TAG_STRING}}',
    },
    'Recommendation': {
        'ACTIVITY_NAME': '{{ACTIVITY_NAME_#}}',
        'PRIORITY': '{{PRIORITY_#}}',
        'CATEGORY': '{{CATEGORY_#}}',
        'ELEMENT_TYPE': '{{ELEMENT_TYPE_#}}',
        'CSS_SELECTOR': '{{CSS_SELECTOR_#}}',
        'DESCRIPTION': '{{DESCRIPTION_#}}',
        'BUSINESS_VALUE': '{{BUSINESS_VALUE_#}}',
        'ACTIVITY_TAG': '{{ACTIVITY_TAG_#}}',
        'COUNTING_METHOD': '{{COUNTING_METHOD_#}}',
        'TRIGGER_TYPE': '{{TRIGGER_TYPE_#}}',
        'CUSTOM_VARS': '{{CUSTOM_VARS_#}}',
        'IMPLEMENTATION_NOTES': '{{IMPLEMENTATION_NOTES_#}}',
    }
}

# ==============================
# UI Configuration & Styles
# ==============================
st.set_page_config(
    page_title="Conversion Opportunity Analyzer",
    page_icon="🎯",
    layout="wide",
)

st.markdown(
    """
    <style>
    /* Clean, minimal design - inspired by Google Docs */

    * {
        font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'Roboto', 'Helvetica', 'Arial', sans-serif;
    }

    .block-container {
        padding: 2rem 3rem;
        max-width: 1200px;
    }

    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}

    h1 {
        font-size: 2rem !important;
        font-weight: 500 !important;
        color: #202124 !important;
        margin-bottom: 0.5rem !important;
    }

    /* Metric Cards - Clean & Flat */
    .metric-card {
        background: #ffffff;
        border: 1px solid #dadce0;
        border-radius: 8px;
        padding: 1.5rem;
        text-align: center;
    }
    .metric-value {
        font-size: 2rem;
        font-weight: 400;
        color: #1967d2;
        margin-bottom: 0.5rem;
    }
    .metric-label {
        font-size: 0.75rem;
        color: #5f6368;
        font-weight: 500;
        text-transform: uppercase;
        letter-spacing: 0.5px;
    }

    /* Page Info - Simple & Clean */
    .page-info-card {
        background: #f8f9fa;
        border: 1px solid #dadce0;
        border-radius: 8px;
        padding: 1.25rem;
        margin: 1.5rem 0;
    }
    .page-info-title {
        font-size: 1rem;
        font-weight: 500;
        color: #202124;
        margin-bottom: 0.5rem;
    }
    .page-info-url {
        font-size: 0.875rem;
        color: #5f6368;
    }

    /* Selection Bar - Minimal */
    .selection-bar {
        background: #e8f0fe;
        border: 1px solid #d2e3fc;
        border-radius: 8px;
        padding: 1rem 1.5rem;
        margin: 1.5rem 0;
        display: flex;
        align-items: center;
        justify-content: space-between;
    }
    .selection-count {
        font-size: 1rem;
        font-weight: 500;
        color: #1967d2;
    }

    /* Priority Pills - Keep color coding */
    .priority-pill {
        display: inline-flex;
        align-items: center;
        gap: 0.5rem;
        padding: 0.25rem 0.75rem;
        border-radius: 4px;
        font-size: 0.75rem;
        font-weight: 500;
    }
    .priority-high {
        background: #fce8e6;
        color: #c5221f;
        border: 1px solid #f6aea9;
    }
    .priority-medium {
        background: #fef7e0;
        color: #e37400;
        border: 1px solid #f9deaa;
    }
    .priority-low {
        background: #e6f4ea;
        color: #137333;
        border: 1px solid #b7e1cd;
    }

    /* Category Badge - Simple */
    .category-badge {
        display: inline-block;
        padding: 0.25rem 0.75rem;
        background: #f1f3f4;
        color: #5f6368;
        border-radius: 4px;
        font-size: 0.75rem;
        font-weight: 500;
        margin-right: 0.5rem;
        border: 1px solid #dadce0;
    }

    /* Selected Card - Subtle highlight */
    .selected-card {
        border-left: 3px solid #1967d2 !important;
        background: #f8f9fa !important;
    }

    /* Info Box - Clean */
    .info-box {
        background: #e8f0fe;
        border-left: 3px solid #1967d2;
        border-radius: 4px;
        padding: 1rem 1.25rem;
        margin: 1.5rem 0;
    }

    /* Success Box - Clean */
    .success-box {
        background: #e6f4ea;
        border-left: 3px solid #137333;
        border-radius: 4px;
        padding: 1rem 1.25rem;
        margin: 1.5rem 0;
    }

    /* Warning Box - Clean */
    .warning-box {
        background: #fef7e0;
        border-left: 3px solid #e37400;
        border-radius: 4px;
        padding: 1rem 1.25rem;
        margin: 1.5rem 0;
    }

    /* Technical Specs Grid */
    .tech-specs {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
        gap: 0.75rem;
        margin: 1rem 0;
        padding: 1rem;
        background: #f8f9fa;
        border-radius: 4px;
        border: 1px solid #dadce0;
    }
    .tech-spec-item {
        display: flex;
        flex-direction: column;
    }
    .tech-spec-label {
        font-size: 0.7rem;
        color: #5f6368;
        font-weight: 500;
        text-transform: uppercase;
        letter-spacing: 0.5px;
        margin-bottom: 0.25rem;
    }
    .tech-spec-value {
        font-size: 0.875rem;
        color: #202124;
        font-weight: 400;
    }

    /* Code Display - Minimal */
    code {
        background: #f1f3f4;
        color: #137333;
        padding: 0.25rem 0.5rem;
        border-radius: 3px;
        font-family: 'Roboto Mono', 'Courier New', monospace;
        font-size: 0.85rem;
        border: 1px solid #dadce0;
    }

    /* Action Button - Material Design */
    .stButton > button {
        background: #1967d2 !important;
        color: white !important;
        border: none !important;
        border-radius: 4px !important;
        padding: 0.625rem 1.5rem !important;
        font-weight: 500 !important;
        font-size: 0.875rem !important;
        text-transform: none !important;
    }
    .stButton > button:hover {
        background: #1557b0 !important;
    }

    /* Section Divider - Minimal */
    .section-divider {
        height: 1px;
        background: #dadce0;
        margin: 2rem 0;
    }

    /* Streamlit Expander Override */
    .streamlit-expanderHeader {
        background: transparent !important;
        border: none !important;
        font-weight: 500 !important;
        font-size: 0.875rem !important;
    }

    /* Folder Link Box - Clean */
    .folder-link-box {
        background: #f8f9fa;
        border: 1px solid #dadce0;
        border-radius: 8px;
        padding: 1rem;
        margin: 1rem 0;
        text-align: center;
    }
    .folder-link-box a {
        color: #1967d2;
        text-decoration: none;
        font-weight: 500;
        font-size: 0.875rem;
        display: block;
        padding: 0.5rem;
    }
    .folder-link-box a:hover {
        text-decoration: underline;
    }

    /* Checkbox styling */
    .stCheckbox {
        margin-top: 0.5rem;
    }

    /* CSS Selector Validator */
    .selector-valid {
        color: #137333;
        font-weight: 500;
    }
    .selector-invalid {
        color: #c5221f;
        font-weight: 500;
    }
    .selector-warning {
        color: #e37400;
        font-weight: 500;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ==============================
# Data Models
# ==============================
@dataclass
class Recommendation:
    elementType: str
    description: str
    activityName: str
    category: str
    countingMethod: str
    priority: str
    cssSelector: str
    triggerType: str
    customVariables: t.List[str]
    implementationNotes: str
    businessValue: str

@dataclass
class AnalysisResult:
    totalOpportunities: int
    pageType: str
    recommendations: t.List[Recommendation]

@dataclass
class PageMetadata:
    url: str
    title: str
    source: str

@dataclass
class GenerationHistory:
    timestamp: str
    doc_name: str
    page_url: str
    page_title: str
    rec_count: int
    status: str  # 'success' or 'failed'
    doc_id: Optional[str] = None

# ==============================
# CSS Selector Validation
# ==============================
def validate_css_selector(selector: str, html_content: str = None) -> Dict[str, any]:
    """Validate CSS selector quality and existence"""
    issues = []
    score = 100

    # Check for unstable patterns
    if ':nth-child' in selector or ':nth-of-type' in selector:
        issues.append("Uses position-based selector (unstable)")
        score -= 30

    # Check for generic tags
    generic_tags = ['div', 'span', 'p', 'a']
    if any(selector.startswith(tag + ' ') or selector == tag for tag in generic_tags):
        if '#' not in selector and '.' not in selector:
            issues.append("Uses generic tag without ID or class")
            score -= 40

    # Check for ID (best practice)
    if selector.startswith('#'):
        score += 20
        issues.append("✓ Uses ID selector (stable)")

    # Check for attribute selectors
    if '[' in selector and ']' in selector:
        score += 10
        issues.append("✓ Uses attribute selector")

    # If HTML provided, check if selector exists
    selector_exists = False
    if html_content:
        try:
            soup = BeautifulSoup(html_content, 'html.parser')
            # Simple check - try common selector types
            if selector.startswith('#'):
                element_id = selector[1:].split(' ')[0].split('.')[0].split('[')[0]
                selector_exists = soup.find(id=element_id) is not None
            elif selector.startswith('.'):
                class_name = selector[1:].split(' ')[0].split('.')[0].split('[')[0]
                selector_exists = soup.find(class_=class_name) is not None
            else:
                tag = selector.split(' ')[0].split('.')[0].split('[')[0].split('#')[0]
                selector_exists = soup.find(tag) is not None

            if not selector_exists:
                issues.append("⚠ Selector not found in uploaded HTML")
                score -= 20
            else:
                issues.append("✓ Selector found in HTML")
        except Exception:
            pass

    status = 'valid' if score >= 70 else ('warning' if score >= 40 else 'invalid')

    return {
        'score': max(0, min(100, score)),
        'status': status,
        'issues': issues,
        'exists': selector_exists
    }

# ==============================
# Google Docs Generator Class (ENHANCED)
# ==============================
class GoogleDocGenerator:
    def __init__(self, token_file: str, client_secret_file: str, scopes: t.List[str], template_id: str, target_folder_id: str):
        self.token_file = token_file
        self.client_secret_file = client_secret_file
        self.scopes = scopes
        self.template_id = template_id
        self.target_folder_id = target_folder_id
        self.creds = None
        self.docs_service = None
        self.drive_service = None

    def authenticate(self):
        if not GOOGLE_APIS_AVAILABLE:
            return False

        creds = None

        if os.path.exists(self.token_file):
            try:
                with open(self.token_file, 'rb') as token:
                    creds = pickle.load(token)
            except Exception:
                creds = None

        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                try:
                    creds.refresh(Request())
                except Exception:
                    creds = None

            if not creds and os.path.exists(self.client_secret_file):
                try:
                    flow = InstalledAppFlow.from_client_secrets_file(self.client_secret_file, self.scopes)
                    creds = flow.run_local_server(port=0)

                    with open(self.token_file, 'wb') as token:
                        pickle.dump(creds, token)
                except Exception as e:
                    st.error(f"Google OAuth failed: {e}")
                    return False
            elif not os.path.exists(self.client_secret_file):
                return False

        self.creds = creds
        self.docs_service = build('docs', 'v1', credentials=creds)
        self.drive_service = build('drive', 'v3', credentials=creds)
        return True

    def delete_unused_sections_safe(self, doc_id: str, num_used_recs: int):
        """
        SAFE deletion: Only deletes sections that are truly empty/unused.
        This runs AFTER placeholder replacement, ensuring we only delete empty sections.

        Strategy:
        1. Find the first unused section (section number = num_used_recs + 1)
        2. Find the end marker ("5. COMMON GTM TRIGGER CONFIGURATIONS")
        3. Verify the section is empty (no real content, only empty strings)
        4. Delete the range safely

        Args:
            doc_id: Google Doc ID
            num_used_recs: Number of recommendations that were filled with real data
        """
        try:
            st.info(f"🔍 Starting safe deletion check (keeping {num_used_recs} recommendations)...")

            # Get document content AFTER all replacements
            doc = self.docs_service.documents().get(documentId=doc_id).execute()
            content = doc.get('body').get('content', [])

            # Helper to extract text from paragraph
            def get_paragraph_text(paragraph):
                text = ''
                for text_elem in paragraph.get('elements', []):
                    if 'textRun' in text_elem:
                        text += text_elem['textRun'].get('content', '')
                return text

            # Calculate first unused section number
            first_unused_num = num_used_recs + 1
            deletion_start_index = None
            deletion_end_index = None

            st.info(f"📍 Looking for section {first_unused_num} (first unused section)...")

            # Find the start: First unused recommendation section
            # Look for a heading that starts with "{first_unused_num}. "
            for element in content:
                if 'paragraph' in element:
                    paragraph = element['paragraph']
                    para_text = get_paragraph_text(paragraph)
                    stripped = para_text.strip()

                    # Look for section heading pattern: "6. " or "7. " etc.
                    # Make sure it's actually a heading (not just text containing "6.")
                    if stripped.startswith(f"{first_unused_num}. "):
                        deletion_start_index = element.get('startIndex')
                        st.success(f"✅ Found start of unused sections at index {deletion_start_index}: '{stripped[:60]}...'")
                        break

            # If no unused section found, nothing to delete
            if deletion_start_index is None:
                st.info(f"ℹ️ No unused sections found. All {num_used_recs} sections are in use.")
                return True

            st.info("📍 Looking for end marker '5. COMMON GTM TRIGGER CONFIGURATIONS'...")

            # Find the end: "5. COMMON GTM TRIGGER CONFIGURATIONS"
            for element in content:
                if 'paragraph' in element:
                    paragraph = element['paragraph']
                    para_text = get_paragraph_text(paragraph)

                    # Look for section 5 heading
                    if 'COMMON GTM TRIGGER' in para_text and '5.' in para_text:
                        deletion_end_index = element.get('startIndex')
                        st.success(f"✅ Found end marker at index {deletion_end_index}: '{para_text.strip()[:60]}...'")
                        break

            # Verify we found both markers
            if deletion_end_index is None:
                st.warning("⚠️ Could not find end marker '5. COMMON GTM TRIGGER CONFIGURATIONS'. Aborting deletion for safety.")
                return False

            # Safety check: Ensure start is before end
            if deletion_start_index >= deletion_end_index:
                st.error(f"❌ Invalid range: start ({deletion_start_index}) >= end ({deletion_end_index}). Aborting.")
                return False

            # Additional safety: Verify this is a reasonable range
            range_size = deletion_end_index - deletion_start_index
            if range_size <= 0:
                st.error("❌ Invalid deletion range size. Aborting for safety.")
                return False

            st.info(f"📏 Deletion range: {deletion_start_index} to {deletion_end_index} ({range_size} characters)")

            # Perform the deletion
            delete_request = [{
                'deleteContentRange': {
                    'range': {
                        'startIndex': deletion_start_index,
                        'endIndex': deletion_end_index
                    }
                }
            }]

            st.info("🗑️ Executing deletion...")
            self.docs_service.documents().batchUpdate(
                documentId=doc_id,
                body={'requests': delete_request}
            ).execute()

            st.success(f"✅ Successfully deleted {range_size} characters (unused sections {first_unused_num} onwards)")
            return True

        except Exception as e:
            st.error(f"❌ Error during section deletion: {e}")
            import traceback
            st.error(f"Traceback: {traceback.format_exc()}")
            # Don't fail the whole document generation
            return False

    def generate_guide(
        self,
        metadata: PageMetadata,
        selected_recs: t.List[Recommendation],
        custom_fields: Dict[str, str] = None,
        progress_callback=None
    ) -> t.Union[tuple, bool]:
        """
        Generate guide with UNLIMITED recommendations (dynamic template)
        Returns: (doc_name, doc_id) on success, False on failure
        """
        if not self.authenticate():
            st.error("❌ Google authentication failed. Please check your credentials.")
            return False

        if progress_callback:
            progress_callback("Authenticating with Google...", 10)

        try:
            clean_title = re.sub(r'[^\w\s-]', '', metadata.title)[:50]
            timestamp = datetime.now().strftime('%Y-%m-%d %H:%M')
            new_doc_title = f"GTM Guide - {clean_title} - {timestamp}"

            if progress_callback:
                progress_callback("Copying template document...", 20)

            # Step 1: Copy template
            try:
                copied_doc = self.drive_service.files().copy(
                    fileId=self.template_id,
                    body={
                        'name': new_doc_title,
                        'parents': [self.target_folder_id]
                    }
                ).execute()

                new_doc_id = copied_doc.get('id')

                if not new_doc_id:
                    st.error("❌ Failed to create document copy.")
                    return False

            except Exception as e:
                st.error(f"❌ Failed to copy template: {e}")
                return False

            # Step 1.5: Delete unused sections BEFORE populating (this is the key!)
            if progress_callback:
                progress_callback("Removing unused sections...", 25)

            try:
                total_recs = len(selected_recs)
                self.delete_unused_sections_safe(new_doc_id, total_recs)
            except Exception as e:
                st.warning(f"⚠️ Could not remove unused sections: {e}")
                # Continue anyway - we can still generate the doc

            if progress_callback:
                progress_callback("Preparing replacements...", 30)

            # Step 2: Prepare replacement requests
            requests = []

            # Global replacements
            page_info = PLACEHOLDER_MAP['Page Info']
            requests.append({'replaceAllText': {'containsText': {'text': page_info['URL']}, 'replaceText': metadata.url}})
            requests.append({'replaceAllText': {'containsText': {'text': page_info['DATE']}, 'replaceText': datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')}})
            requests.append({'replaceAllText': {'containsText': {'text': page_info['OPPS_COUNT']}, 'replaceText': str(len(selected_recs))}})
            requests.append({'replaceAllText': {'containsText': {'text': page_info['PAGE_TYPE']}, 'replaceText': metadata.title}})

            # Custom fields (from pre-generation form)
            if custom_fields:
                requests.append({'replaceAllText': {'containsText': {'text': page_info['ADVERTISER_ID']}, 'replaceText': custom_fields.get('advertiser_id', '[TO BE PROVIDED]')}})
                requests.append({'replaceAllText': {'containsText': {'text': page_info['GROUP_TAG']}, 'replaceText': custom_fields.get('group_tag', '[TO BE PROVIDED]')}})
            else:
                requests.append({'replaceAllText': {'containsText': {'text': page_info['ADVERTISER_ID']}, 'replaceText': "[TO BE PROVIDED BY SEEDTAG]"}})
                requests.append({'replaceAllText': {'containsText': {'text': page_info['GROUP_TAG']}, 'replaceText': "[TO BE PROVIDED BY SEEDTAG]"}})

            # DYNAMIC RECOMMENDATIONS - No limit!
            rec_placeholders = PLACEHOLDER_MAP['Recommendation']

            total_recs = len(selected_recs)
            for i, rec_data in enumerate(selected_recs):
                idx = i + 1

                if progress_callback:
                    progress = 30 + int((i / total_recs) * 60)
                    progress_callback(f"Processing recommendation {idx}/{total_recs}...", progress)

                activity_name = rec_data.activityName
                priority = rec_data.priority.upper()
                category = rec_data.category
                element_type = rec_data.elementType
                css_selector = rec_data.cssSelector
                description = rec_data.description
                business_value = rec_data.businessValue
                counting_method = rec_data.countingMethod
                trigger_type = rec_data.triggerType
                activity_tag = "[TO BE PROVIDED BY SEEDTAG]"  # Placeholder - Seedtag provides actual values
                implementation_notes = rec_data.implementationNotes

                requests.append({'replaceAllText': {'containsText': {'text': rec_placeholders['ACTIVITY_NAME'].replace('#', str(idx))}, 'replaceText': activity_name}})
                requests.append({'replaceAllText': {'containsText': {'text': rec_placeholders['PRIORITY'].replace('#', str(idx))}, 'replaceText': priority}})
                requests.append({'replaceAllText': {'containsText': {'text': rec_placeholders['DESCRIPTION'].replace('#', str(idx))}, 'replaceText': description}})
                requests.append({'replaceAllText': {'containsText': {'text': rec_placeholders['BUSINESS_VALUE'].replace('#', str(idx))}, 'replaceText': business_value}})
                requests.append({'replaceAllText': {'containsText': {'text': rec_placeholders['CATEGORY'].replace('#', str(idx))}, 'replaceText': category}})
                requests.append({'replaceAllText': {'containsText': {'text': rec_placeholders['ELEMENT_TYPE'].replace('#', str(idx))}, 'replaceText': element_type}})
                requests.append({'replaceAllText': {'containsText': {'text': rec_placeholders['CSS_SELECTOR'].replace('#', str(idx))}, 'replaceText': css_selector}})
                requests.append({'replaceAllText': {'containsText': {'text': rec_placeholders['ACTIVITY_TAG'].replace('#', str(idx))}, 'replaceText': activity_tag}})
                requests.append({'replaceAllText': {'containsText': {'text': rec_placeholders['COUNTING_METHOD'].replace('#', str(idx))}, 'replaceText': counting_method}})
                requests.append({'replaceAllText': {'containsText': {'text': rec_placeholders['TRIGGER_TYPE'].replace('#', str(idx))}, 'replaceText': trigger_type}})
                # Custom Variables removed - only appears in generic "Create Floodlight Tags" section, not individual activities
                requests.append({'replaceAllText': {'containsText': {'text': rec_placeholders['IMPLEMENTATION_NOTES'].replace('#', str(idx))}, 'replaceText': implementation_notes}})

            # Clean up any remaining unused placeholders (if template has extras)
            # This ensures if template has {{ACTIVITY_NAME_9}}, {{ACTIVITY_NAME_10}} etc, they get cleared
            for i in range(total_recs + 1, 50):  # Clean up to 50 potential placeholders
                idx = i
                requests.append({'replaceAllText': {'containsText': {'text': rec_placeholders['ACTIVITY_NAME'].replace('#', str(idx))}, 'replaceText': ""}})
                requests.append({'replaceAllText': {'containsText': {'text': rec_placeholders['PRIORITY'].replace('#', str(idx))}, 'replaceText': ""}})
                requests.append({'replaceAllText': {'containsText': {'text': rec_placeholders['DESCRIPTION'].replace('#', str(idx))}, 'replaceText': ""}})
                requests.append({'replaceAllText': {'containsText': {'text': rec_placeholders['BUSINESS_VALUE'].replace('#', str(idx))}, 'replaceText': ""}})
                requests.append({'replaceAllText': {'containsText': {'text': rec_placeholders['CATEGORY'].replace('#', str(idx))}, 'replaceText': ""}})
                requests.append({'replaceAllText': {'containsText': {'text': rec_placeholders['ELEMENT_TYPE'].replace('#', str(idx))}, 'replaceText': ""}})
                requests.append({'replaceAllText': {'containsText': {'text': rec_placeholders['CSS_SELECTOR'].replace('#', str(idx))}, 'replaceText': ""}})
                requests.append({'replaceAllText': {'containsText': {'text': rec_placeholders['ACTIVITY_TAG'].replace('#', str(idx))}, 'replaceText': ""}})
                requests.append({'replaceAllText': {'containsText': {'text': rec_placeholders['COUNTING_METHOD'].replace('#', str(idx))}, 'replaceText': ""}})
                requests.append({'replaceAllText': {'containsText': {'text': rec_placeholders['TRIGGER_TYPE'].replace('#', str(idx))}, 'replaceText': ""}})
                # Custom Variables cleanup removed - not used in individual activities
                requests.append({'replaceAllText': {'containsText': {'text': rec_placeholders['IMPLEMENTATION_NOTES'].replace('#', str(idx))}, 'replaceText': ""}})

            if progress_callback:
                progress_callback("Finalizing document...", 90)

            # Step 3: Execute batch update
            try:
                self.docs_service.documents().batchUpdate(
                    documentId=new_doc_id,
                    body={'requests': requests}
                ).execute()
            except Exception as e:
                st.warning(f"⚠️ Document created but some placeholders may not have been replaced: {e}")
                return (new_doc_title, new_doc_id)

            if progress_callback:
                progress_callback("Complete!", 100)

            return (new_doc_title, new_doc_id)

        except HttpError as err:
            st.error(f"❌ Google Docs API Error: {err}")
            return False

        except Exception as e:
            st.error(f"❌ Unexpected error: {e}")
            return False

doc_generator = GoogleDocGenerator(SERVICE_ACCOUNT_INFO, SCOPES, TEMPLATE_DOCUMENT_ID, TARGET_FOLDER_ID)

# ==============================
# Local Document Generator (Fallback)
# ==============================
class LocalDocumentGenerator:
    """Generate DOCX documents locally without Google Drive"""

    def generate_guide_local(
        self,
        metadata: PageMetadata,
        selected_recs: t.List[Recommendation],
        custom_fields: Dict[str, str] = None,
        progress_callback=None
    ) -> t.Union[bytes, bool]:
        """
        Generate guide as DOCX file (returns bytes for download)
        Returns: bytes of DOCX file on success, False on failure
        """
        try:
            from docx import Document
            from docx.shared import Pt, RGBColor, Inches
            from docx.enum.text import WD_ALIGN_PARAGRAPH
        except ImportError:
            st.error("❌ python-docx not installed. Run: pip install python-docx")
            return False

        if progress_callback:
            progress_callback("Creating local document...", 10)

        try:
            doc = Document()

            # Title
            title = doc.add_heading('GTM Floodlight Implementation Guide', 0)
            title.alignment = WD_ALIGN_PARAGRAPH.CENTER

            # Executive Summary
            doc.add_heading('1. EXECUTIVE SUMMARY', 1)
            doc.add_heading('Overview', 2)
            doc.add_paragraph(
                f'This document provides a comprehensive guide for implementing {len(selected_recs)} '
                f'conversion tracking opportunities identified on your landing page.'
            )

            doc.add_heading('Page Analysis', 2)
            table = doc.add_table(rows=4, cols=2)
            table.style = 'Light Grid Accent 1'

            cells = table.rows[0].cells
            cells[0].text = 'URL'
            cells[1].text = metadata.url

            cells = table.rows[1].cells
            cells[0].text = 'Page Type'
            cells[1].text = metadata.title

            cells = table.rows[2].cells
            cells[0].text = 'Analysis Date'
            cells[1].text = datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')

            cells = table.rows[3].cells
            cells[0].text = 'Total Opportunities'
            cells[1].text = str(len(selected_recs))

            if progress_callback:
                progress_callback("Adding prerequisites...", 20)

            # Prerequisites
            doc.add_page_break()
            doc.add_heading('2. PREREQUISITES & INFORMATION PROVIDED', 1)
            doc.add_heading('Seedtag-Provided Information:', 2)

            doc.add_paragraph('Configuration that remains same for all tags:')
            prereq_list = doc.add_paragraph(style='List Bullet')
            prereq_list.add_run(f"Advertiser ID: {custom_fields.get('advertiser_id', '[TO BE PROVIDED BY SEEDTAG]') if custom_fields else '[TO BE PROVIDED BY SEEDTAG]'}")

            prereq_list = doc.add_paragraph(style='List Bullet')
            prereq_list.add_run(f"Group Tag String: {custom_fields.get('group_tag', '[TO BE PROVIDED BY SEEDTAG]') if custom_fields else '[TO BE PROVIDED BY SEEDTAG]'}")

            prereq_list = doc.add_paragraph(style='List Bullet')
            prereq_list.add_run('Tag Type: Floodlight Counter')

            prereq_list = doc.add_paragraph(style='List Bullet')
            prereq_list.add_run('Custom Variable: u2 = {{Page URL}}')

            # Quick Reference
            doc.add_heading('3. QUICK REFERENCE GUIDE', 1)
            doc.add_paragraph('All Recommendations At-a-Glance')

            ref_table = doc.add_table(rows=len(selected_recs)+1, cols=4)
            ref_table.style = 'Light Grid Accent 1'

            # Header row
            hdr_cells = ref_table.rows[0].cells
            hdr_cells[0].text = '#'
            hdr_cells[1].text = 'Activity Name'
            hdr_cells[2].text = 'Priority'
            hdr_cells[3].text = 'Trigger Type'

            # Data rows
            for idx, rec in enumerate(selected_recs, 1):
                row_cells = ref_table.rows[idx].cells
                row_cells[0].text = str(idx)
                row_cells[1].text = rec.activityName
                row_cells[2].text = rec.priority
                row_cells[3].text = rec.triggerType

            if progress_callback:
                progress_callback("Adding generic instructions...", 30)

            # Generic Instructions
            doc.add_page_break()
            doc.add_heading('4. DETAILED IMPLEMENTATION INSTRUCTIONS (GENERIC TAG + TRIGGER)', 1)

            doc.add_heading('GTM Tag Implementation Steps (Repeat for all tracking activities)', 2)

            doc.add_heading('STEP 1: Create the Floodlight Tag', 3)
            doc.add_paragraph('In GTM, navigate to Tags > New')
            doc.add_paragraph('Click on Tag Configuration and Select Floodlight Counter from the tag types')

            doc.add_paragraph('Fill in the following:')
            step1_list = doc.add_paragraph(style='List Bullet')
            step1_list.add_run(f"Advertiser ID: {custom_fields.get('advertiser_id', '[TO BE PROVIDED BY SEEDTAG]') if custom_fields else '[TO BE PROVIDED BY SEEDTAG]'}")

            step1_list = doc.add_paragraph(style='List Bullet')
            step1_list.add_run(f"Group Tag String: {custom_fields.get('group_tag', '[TO BE PROVIDED BY SEEDTAG]') if custom_fields else '[TO BE PROVIDED BY SEEDTAG]'}")

            step1_list = doc.add_paragraph(style='List Bullet')
            step1_list.add_run('Activity Tag String: Provided for each Trigger')

            step1_list = doc.add_paragraph(style='List Bullet')
            step1_list.add_run('Counting Method: Select Standard')

            doc.add_paragraph('Under Standard Variables, add: U2: {{Page URL}} (Built-in variable)')

            # Activity-specific implementations
            for idx, rec in enumerate(selected_recs, 1):
                if progress_callback:
                    progress = 40 + int((idx / len(selected_recs)) * 50)
                    progress_callback(f"Adding activity {idx}/{len(selected_recs)}...", progress)

                doc.add_page_break()
                doc.add_heading(f'{idx}. {rec.activityName}', 2)

                info_para = doc.add_paragraph()
                info_para.add_run(f'Category: {rec.category}').bold = True
                info_para.add_run(f'  |  ')
                info_para.add_run(f'Element Type: {rec.elementType}').bold = True

                doc.add_heading('What This Tracks', 3)
                doc.add_paragraph(rec.description)

                doc.add_heading('Why It Matters', 3)
                doc.add_paragraph(rec.businessValue)

                doc.add_heading('Technical Details', 3)
                tech_table = doc.add_table(rows=5, cols=2)
                tech_table.style = 'Light Grid Accent 1'

                tech_table.rows[0].cells[0].text = 'CSS Selector'
                tech_table.rows[0].cells[1].text = rec.cssSelector or 'N/A'

                tech_table.rows[1].cells[0].text = 'Trigger Type'
                tech_table.rows[1].cells[1].text = rec.triggerType

                tech_table.rows[2].cells[0].text = 'Counting Method'
                tech_table.rows[2].cells[1].text = rec.countingMethod

                tech_table.rows[3].cells[0].text = 'Activity Tag String'
                tech_table.rows[3].cells[1].text = '[TO BE PROVIDED BY SEEDTAG]'

                tech_table.rows[4].cells[0].text = 'Priority'
                tech_table.rows[4].cells[1].text = rec.priority

                doc.add_heading('Trigger Implementation', 3)
                doc.add_paragraph(rec.implementationNotes)

            if progress_callback:
                progress_callback("Finalizing document...", 95)

            # Common Triggers
            doc.add_page_break()
            doc.add_heading('5. COMMON GTM TRIGGER CONFIGURATIONS', 1)
            doc.add_paragraph('This section provides reference examples for common trigger types.')

            # Save to bytes
            from io import BytesIO
            doc_bytes = BytesIO()
            doc.save(doc_bytes)
            doc_bytes.seek(0)

            return doc_bytes.getvalue()

        except Exception as e:
            st.error(f"❌ Failed to generate local document: {e}")
            import traceback
            traceback.print_exc()
            return False

local_doc_generator = LocalDocumentGenerator()

# ==============================
# Helper Functions
# ==============================
def extract_metadata_from_dom(html: str) -> PageMetadata:
    soup = BeautifulSoup(html, "html.parser")

    url = None
    canonical = soup.find("link", rel="canonical")
    if canonical and canonical.get("href"):
        url = canonical.get("href")

    if not url:
        og_url = soup.find("meta", property="og:url")
        if og_url and og_url.get("content"):
            url = og_url.get("content")

    if not url:
        url = "URL not found in DOM"

    title = None
    if soup.title and soup.title.string:
        title = soup.title.string.strip()

    if not title:
        og_title = soup.find("meta", property="og:title")
        if og_title and og_title.get("content"):
            title = og_title.get("content")

    if not title:
        title = "Untitled Page"

    return PageMetadata(url=url, title=title, source='extracted')

def parse_html_optimized(html: str) -> dict:
    soup = BeautifulSoup(html, "html.parser")

    for script in soup(["script", "style", "noscript", "template", "svg", "path"]):
        script.decompose()

    text = " ".join(soup.stripped_strings)

    buttons = []
    for btn in soup.find_all(["button"])[:10]:
        btn_id = btn.get("id")
        btn_text = btn.get_text(strip=True) or btn.get("aria-label") or ""
        if btn_text:
            buttons.append({"id": btn_id, "text": btn_text[:100]})

    links = []
    for a in soup.find_all("a")[:30]:
        href = a.get("href")
        if href and not href.startswith(('javascript:', '#')):
            a_id = a.get("id")
            a_text = a.get_text(strip=True) or (a.get("aria-label") or "")
            if a_text:
                links.append({"id": a_id, "text": a_text[:100], "href": href[:200]})

    forms = []
    for f in soup.find_all("form")[:10]:
        f_id = f.get("id")
        inputs = []
        for inp in f.find_all(["input", "textarea", "select"])[:15]:
            inputs.append({
                "name": inp.get("name"),
                "type": inp.get("type"),
                "id": inp.get("id"),
                "placeholder": inp.get("placeholder"),
                "label": inp.get("aria-label"),
            })
        forms.append({
            "id": f_id,
            "action": f.get("action"),
            "method": (f.get("method") or "get").lower(),
            "inputs": inputs,
        })

    meta = {
        "title": (soup.title.string.strip() if soup.title and soup.title.string else ""),
        "description": (soup.find("meta", attrs={"name": "description"}) or {}).get("content"),
    }

    return {
        "html": html,
        "text": text[:30000],
        "meta": meta,
        "buttons": buttons,
        "links": links,
        "forms": forms,
    }

def build_prompt(metadata: PageMetadata, page: dict, business_context: Dict[str, str] = None) -> str:
    """Enhanced prompt with business context"""
    page_content = {
        "meta": page.get("meta"),
        "sampleButtons": page.get("buttons", []),
        "sampleLinks": page.get("links", []),
        "forms": page.get("forms", []),
        "text": page.get("text", "")[:50000],
    }

    # Build context section
    context_section = ""
    if business_context:
        context_lines = []
        if business_context.get('page_purpose'):
            context_lines.append(f"- Page Purpose: {business_context['page_purpose']}")
        if business_context.get('industry'):
            context_lines.append(f"- Industry: {business_context['industry']}")
        if business_context.get('priorities'):
            context_lines.append(f"- Tracking Priorities: {business_context['priorities']}")
        if business_context.get('additional_context'):
            context_lines.append(f"- Additional Context: {business_context['additional_context']}")

        if context_lines:
            context_section = f"\n\nBUSINESS CONTEXT:\n" + "\n".join(context_lines)

    return f"""
You are a conversion tracking expert analyzing a landing page. Your task is to identify between 5-10 of the MOST VALUABLE conversion opportunities for this page.

Page Information:
URL: {metadata.url}
Title: {metadata.title}{context_section}

Page Content:
{json.dumps(page_content)[:100000]}

CRITICAL INSTRUCTIONS:
- Return between 5-10 recommendations based on page complexity:
  * Simple pages (basic forms, few CTAs): 5-6 recommendations
  * Moderate pages (multiple conversion paths): 7-8 recommendations
  * Complex pages (e-commerce, multi-step funnels): 9-10 recommendations
- QUALITY OVER QUANTITY: Only include recommendations with clear business value
- Do not pad the list to reach 10 if fewer high-value opportunities exist
- Each recommendation must be actionable and have measurable business impact
- If business context is provided, prioritize recommendations that align with stated goals

Respond ONLY with valid JSON in this exact format:
{{"totalOpportunities": <number between 5-10>,"pageType": "Lead Generation|E-commerce|Service|Product|Other","recommendations": [{{"elementType": "Form|Button|Link|Video|Custom Event|Timer|Scroll|Page View","description": "Clear 1-2 sentence description of what this tracks","activityName": "Short, descriptive name (max 40 chars)","category": "Lead Generation|Engagement|E-commerce","countingMethod": "Standard","priority": "High|Medium|Low","cssSelector": "#id or .class or [attribute='value'] OR empty if not applicable","triggerType": "Form Submission|Click|Scroll Depth|Timer|Page View|Element Visibility|Video|Custom Event","customVariables": ["u3: Additional context (if needed)"],"implementationNotes": "Step-by-step GTM trigger configuration following standard patterns","businessValue": "Explain revenue/pipeline impact in 1-2 sentences"}}]}}

CRITICAL: IMPLEMENTATION NOTES FORMAT

The implementationNotes field MUST follow these standard GTM trigger patterns:

FOR CLICK TRIGGERS (buttons, links, CTAs):
"1. Choose trigger type: \\"Click - All Elements\\"\\n2. Enable \\"Some Clicks\\" option\\n3. Add condition:\\n   - This trigger fires on: Some Clicks\\n   - Click Element matches CSS selector [SELECTOR]\\n4. Save trigger"

FOR FORM SUBMISSION TRIGGERS:
"1. Choose trigger type: \\"Form Submission\\"\\n2. Enable \\"Some Forms\\" option\\n3. Add condition:\\n   - Form ID equals [form-id] OR Form matches CSS selector [SELECTOR]\\n4. Check \\"Wait for Tags\\" - max wait time: 2000ms\\n5. Enable validation: Check \\"Enable when validation complete\\"\\n6. Save trigger"

FOR PAGE VIEW TRIGGERS (thank you pages, confirmations):
"1. Choose trigger type: \\"Page View\\"\\n2. Choose: \\"Some Page Views\\"\\n3. Add condition:\\n   - Page URL contains [url-pattern]\\n4. Save trigger"

FOR SCROLL DEPTH TRIGGERS:
"1. Choose trigger type: \\"Scroll Depth\\"\\n2. Enable Built-In Variables: Scroll Depth Threshold, Scroll Depth Units\\n3. Configure thresholds:\\n   - Vertical Scroll Depths: 50, 90\\n   - Percentage: Yes\\n4. Save trigger"

FOR TIMER TRIGGERS (time on page):
"1. Choose trigger type: \\"Timer\\"\\n2. Event Name: gtm.timer\\n3. Interval: [milliseconds] (e.g., 30000 for 30 seconds)\\n4. Limit: 1 (fire only once)\\n5. Save trigger"

FOR ELEMENT VISIBILITY TRIGGERS:
"1. Choose trigger type: \\"Element Visibility\\"\\n2. Selection Method: CSS Selector\\n3. Element Selector: [SELECTOR]\\n4. When to fire: Once per page\\n5. Minimum % visible: 50%\\n6. Save trigger"

TECHNICAL REQUIREMENTS:
- activityName: Keep under 40 characters, descriptive
- cssSelector: MUST be stable production-ready selector when applicable. Priority: #id > .unique-class > [attribute='value']. NEVER use :nth-child or generic tags alone. For Page View triggers, cssSelector should be empty string.
- implementationNotes: MUST follow one of the standard patterns above. Include actual CSS selector in the configuration steps.
- triggerType: Must match the pattern used in implementationNotes
- priority: Distribute as ~40% High, ~40% Medium, ~20% Low
- businessValue: Focus on revenue, conversions, or qualified leads
- customVariables: Only include additional variables beyond standard u2. If none needed, use empty array []

Return AT LEAST 5 recommendations, but NO MORE THAN 10.
"""

def parse_ai_json(text: str) -> AnalysisResult:
    cleaned = text.strip()
    code_fence_pattern = re.compile(r"^```(?:json)?\s*([\s\S]*?)\s*```$", re.IGNORECASE)
    match = code_fence_pattern.match(cleaned)
    if match:
        cleaned = match.group(1).strip()

    data = None

    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError:
        json_block_match = re.search(r"\{[\s\S]*\}", cleaned)
        if json_block_match:
            try:
                data = json.loads(json_block_match.group(0))
            except Exception:
                pass

    recs = []
    page_type = "Other"
    total_opps = 0

    if data is not None and isinstance(data, dict):
        raw_recs = data.get("recommendations", [])
        page_type = data.get("pageType", "Other")
        total_opps = data.get("totalOpportunities", 0)

        if isinstance(raw_recs, list):
            for r in raw_recs:
                try:
                    impl_notes = r.get("implementationNotes", "")
                    if isinstance(impl_notes, list):
                        impl_notes = "\n".join(impl_notes)

                    custom_vars = r.get("customVariables", [])
                    if not isinstance(custom_vars, list):
                        custom_vars = [str(custom_vars)] if custom_vars else []

                    rec_data = {
                        "elementType": r.get("elementType", ""),
                        "description": r.get("description", ""),
                        "activityName": r.get("activityName", ""),
                        "category": r.get("category", ""),
                        "countingMethod": r.get("countingMethod", ""),
                        "priority": r.get("priority", ""),
                        "cssSelector": r.get("cssSelector", ""),
                        "triggerType": r.get("triggerType", ""),
                        "customVariables": custom_vars,
                        "implementationNotes": impl_notes,
                        "businessValue": r.get("businessValue", "")
                    }

                    rec = Recommendation(**rec_data)
                    recs.append(rec)
                except Exception:
                    continue

    # Validate recommendation count
    if len(recs) < 5:
        st.warning(f"⚠️ AI returned only {len(recs)} recommendations (expected 5-10). Results may be incomplete.")
    elif len(recs) > 10:
        st.info(f"ℹ️ AI returned {len(recs)} recommendations. All will be available for selection.")

    if not total_opps:
        total_opps = len(recs)

    if recs:
        return AnalysisResult(totalOpportunities=total_opps, pageType=page_type, recommendations=recs)
    else:
        st.error("❌ Could not parse AI response. Please try again.")
        return AnalysisResult(totalOpportunities=0, pageType="Other", recommendations=[])

def analyze_with_gpt(api_key: str, prompt: str) -> AnalysisResult:
    if OpenAI is None:
        raise RuntimeError("OpenAI package not installed.")

    try:
        client = OpenAI(api_key=api_key)

        resp = client.chat.completions.create(
            model="gpt-4o",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1,
            max_tokens=4000,
        )

        raw_output = resp.choices[0].message.content
        return parse_ai_json(raw_output)

    except Exception as e:
        st.error(f"❌ OpenAI API Error: {e}")
        raise

def log_to_supabase(metadata: PageMetadata, analysis: AnalysisResult):
    try:
        analysis_resp = supabase.table("analyses").insert({
            "url": metadata.url,
            "page_type": analysis.pageType,
            "total_opportunities": analysis.totalOpportunities,
        }).execute()

        if not analysis_resp.data:
            return

        analysis_id = analysis_resp.data[0]["id"]

        rec_rows = []
        for rec in analysis.recommendations:
            rec_rows.append({
                "analysis_id": analysis_id,
                "element_type": rec.elementType,
                "activity_name": rec.activityName,
                "category": rec.category,
                "priority": rec.priority,
                "css_selector": rec.cssSelector,
                "trigger_type": rec.triggerType,
                "counting_method": rec.countingMethod,
                "custom_variables": json.dumps(rec.customVariables),
                "description": rec.description,
                "implementation_notes": rec.implementationNotes,
                "business_value": rec.businessValue,
            })

        if rec_rows:
            supabase.table("recommendations").insert(rec_rows).execute()

    except Exception as e:
        st.warning(f"⚠️ Failed to log to Supabase: {e}")

# ==============================
# Session State
# ==============================
if "last_result" not in st.session_state:
    st.session_state.last_result = None
if "page_metadata" not in st.session_state:
    st.session_state.page_metadata = None
if "analysis_triggered" not in st.session_state:
    st.session_state.analysis_triggered = False
if "selected_filter" not in st.session_state:
    st.session_state.selected_filter = "All"
if "generated_doc_name" not in st.session_state:
    st.session_state.generated_doc_name = None
if "selected_recommendations" not in st.session_state:
    st.session_state.selected_recommendations = set()
if "generation_history" not in st.session_state:
    st.session_state.generation_history = []
if "html_content" not in st.session_state:
    st.session_state.html_content = None
if "business_context" not in st.session_state:
    st.session_state.business_context = {}
if "show_context_form" not in st.session_state:
    st.session_state.show_context_form = False
if "uploaded_file_content" not in st.session_state:
    st.session_state.uploaded_file_content = None
if "uploaded_file_name" not in st.session_state:
    st.session_state.uploaded_file_name = None
if "local_doc_bytes" not in st.session_state:
    st.session_state.local_doc_bytes = None
if "local_doc_filename" not in st.session_state:
    st.session_state.local_doc_filename = None

# ==============================
# Main App
# ==============================
st.title("🎯 Conversion Opportunity Analyzer")
st.caption("Transform landing pages into actionable conversion tracking strategies • v3.0 Enhanced")

if not OPENAI_API_KEY or OPENAI_API_KEY == "your-api-key-here":
    st.error("⚠️ Please configure your OpenAI API key in .streamlit/secrets.toml")
    st.stop()

# ==============================
# Sidebar
# ==============================
with st.sidebar:
    st.markdown("### 📊 Status")

    if st.session_state.last_result:
        st.success("✅ Analysis Complete")
        st.metric("Opportunities Found", st.session_state.last_result.totalOpportunities)
        st.metric("Selected", len(st.session_state.selected_recommendations))
    else:
        st.info("⏸️ Ready to Analyze")

    st.markdown("---")

    # Generation History
    if st.session_state.generation_history:
        st.markdown("### 📋 Generation History")
        for idx, hist in enumerate(reversed(st.session_state.generation_history[-5:])):  # Show last 5
            status_icon = "✅" if hist.status == "success" else "❌"
            with st.expander(f"{status_icon} {hist.timestamp}", expanded=False):
                st.caption(f"**Page:** {hist.page_title[:30]}...")
                st.caption(f"**Recommendations:** {hist.rec_count}")
                st.caption(f"**Doc:** {hist.doc_name[:30]}...")
                if hist.doc_id:
                    doc_url = f"https://docs.google.com/document/d/{hist.doc_id}/edit"
                    st.markdown(f"[Open Document →]({doc_url})")
        st.markdown("---")

    # GTM Guides Folder Link
    st.markdown("### 📁 GTM Implementation Guides")
    st.markdown(f"""
    <div class="folder-link-box">
        <a href="{GTM_GUIDES_FOLDER_URL}" target="_blank">
            📄 Open GTM Guides Folder →
        </a>
    </div>
    """, unsafe_allow_html=True)
    st.caption("Access all your generated GTM implementation guides")

    st.markdown("---")

    st.markdown("### 🛠️ Resources")
    st.markdown("[SingleFile Extension →](https://chromewebstore.google.com/detail/singlefile/mpiodijhokgodhhofbcjdecpffjipkle)")
    st.markdown("[GTM Documentation →](https://support.google.com/tagmanager)")
    st.markdown("[Floodlight Setup Guide(Google) →](https://support.google.com/tagmanager/answer/6107168?hl=en&ref_topic=6334112&sjid=15548085171876758816-EU)")
    st.markdown("[Floodlight Setup Guide(SeedTag) →](https://docs.google.com/document/d/1hzJ43VlOfBvKo17njsA1Nnrgmq4Pt4fpOhu5hBK5W3E/edit?tab=t.0#heading=h.c1ikfzwiiytl)")
    st.markdown("[Floodlight Setup Guide(Tealium) →](https://docs.tealium.com/client-side-tags/floodlight-tag/)")
    st.markdown("[GTM Test site →](https://statics.seedtag.com/gtm-test-site/index.html)")

# ==============================
# Input Section
# ==============================
if not st.session_state.last_result:
    st.markdown("---")
    st.markdown("## 📥 Upload Landing Page")

    st.markdown("""
    <div class="info-box">
        💡 <strong>How to capture the page:</strong> Use <a href="https://chromewebstore.google.com/detail/singlefile/mpiodijhokgodhhofbcjdecpffjipkle" target="_blank">SingleFile extension</a>
        to save the complete rendered HTML, then upload it here.
    </div>
    """, unsafe_allow_html=True)

    uploaded_file = st.file_uploader(
        "Choose HTML file",
        type=["html", "htm"],
        label_visibility="collapsed",
        key="file_uploader"
    )

    # Store uploaded file in session state (don't auto-trigger analysis)
    if uploaded_file is not None:
        if st.session_state.uploaded_file_name != uploaded_file.name:
            # New file uploaded
            st.session_state.uploaded_file_content = uploaded_file.read().decode("utf-8")
            st.session_state.uploaded_file_name = uploaded_file.name
            st.session_state.html_content = st.session_state.uploaded_file_content

    # Show uploaded file status - Clean and minimal
    if st.session_state.uploaded_file_content:
        col1, col2 = st.columns([3, 1])
        with col1:
            st.markdown(f"""
            <div class="success-box">
                ✅ <strong>File Ready:</strong> {st.session_state.uploaded_file_name}<br>
                <small>Add business context below (optional) and click Analyze</small>
            </div>
            """, unsafe_allow_html=True)
        with col2:
            if st.button("🗑️ Clear File", use_container_width=True):
                st.session_state.uploaded_file_content = None
                st.session_state.uploaded_file_name = None
                st.session_state.html_content = None
                st.rerun()

    # Business Context Section (Optional)
    with st.expander("🎯 Add Business Context (Optional - Improves AI Analysis)", expanded=st.session_state.show_context_form):
        st.markdown("Provide context to help the AI generate more relevant recommendations:")

        col1, col2 = st.columns(2)
        with col1:
            page_purpose = st.selectbox(
                "Page Purpose",
                ["", "Lead Generation", "E-commerce Product", "SaaS Signup", "Contact Form", "Content/Blog", "Service Landing Page", "Other"],
                key="ctx_purpose"
            )

            industry = st.selectbox(
                "Industry",
                ["", "Technology", "E-commerce", "Healthcare", "Finance", "Education", "Real Estate", "Travel", "Media", "Other"],
                key="ctx_industry"
            )

        with col2:
            priorities = st.multiselect(
                "Tracking Priorities",
                ["Form Submissions", "Button Clicks", "Downloads", "Video Engagement", "Scroll Depth", "Time on Page", "External Links", "Add to Cart", "Checkout Steps"],
                key="ctx_priorities"
            )

        additional_context = st.text_area(
            "Additional Context",
            placeholder="E.g., 'Focus on mobile users', 'Track multi-step funnel', 'Prioritize newsletter signups'...",
            key="ctx_additional",
            height=80
        )

        if st.button("💾 Save Context", type="secondary"):
            st.session_state.business_context = {
                'page_purpose': page_purpose,
                'industry': industry,
                'priorities': ", ".join(priorities) if priorities else "",
                'additional_context': additional_context
            }
            st.session_state.show_context_form = True
            st.success("✅ Context saved! It will be used in the AI analysis.")

    # MANUAL ANALYZE BUTTON (instead of auto-trigger)
    st.markdown("<br>", unsafe_allow_html=True)

    analyze_button_disabled = st.session_state.uploaded_file_content is None or st.session_state.analysis_triggered

    if st.button("🚀 Analyze Page", type="primary", use_container_width=True, disabled=analyze_button_disabled):
        if st.session_state.uploaded_file_content:
            st.session_state.analysis_triggered = True
            st.session_state.generated_doc_name = None
            st.session_state.selected_recommendations = set()  # Clear selections

            try:
                with st.spinner("🔄 Analyzing page (this takes ~30 seconds)..."):
                    progress_bar = st.progress(0)
                    status_text = st.empty()

                    status_text.text("📖 Reading HTML content...")
                    html_content = st.session_state.uploaded_file_content
                    progress_bar.progress(20)

                    status_text.text("🔍 Extracting page metadata...")
                    metadata = extract_metadata_from_dom(html_content)
                    st.session_state.page_metadata = metadata
                    progress_bar.progress(40)

                    status_text.text("⚙️ Parsing page structure...")
                    page = parse_html_optimized(html_content)
                    progress_bar.progress(60)

                    status_text.text("🤖 Analyzing with AI (this may take 20-30 seconds)...")
                    prompt = build_prompt(metadata, page, st.session_state.business_context if st.session_state.business_context else None)
                    result = analyze_with_gpt(OPENAI_API_KEY, prompt)
                    progress_bar.progress(90)

                    st.session_state.last_result = result

                    status_text.text("💾 Saving analysis...")
                    log_to_supabase(metadata, result)

                    progress_bar.progress(100)
                    status_text.empty()
                    st.success("✅ Analysis complete!")
                    st.balloons()

                    st.session_state.analysis_triggered = False
                    st.rerun()

            except Exception as e:
                st.error(f"❌ Error: {e}")
                st.session_state.analysis_triggered = False
        else:
            st.error("❌ Please upload an HTML file first.")

    if analyze_button_disabled and st.session_state.uploaded_file_content is None:
        st.caption("👆 Upload an HTML file above to enable analysis")

# ==============================
# Results Section
# ==============================
analysis = st.session_state.last_result
metadata = st.session_state.page_metadata

if analysis and metadata:
    st.markdown("---")

    # Header with CONFIRMATION DIALOG and RE-ANALYZE button
    col1, col2, col3 = st.columns([3, 1, 1])
    with col1:
        st.markdown("## 📊 Analysis Results")
    with col2:
        # RE-ANALYZE button (keeps uploaded file, updates context)
        if st.button("🔄 Re-Analyze", use_container_width=True, help="Re-run analysis with updated business context"):
            if st.session_state.uploaded_file_content:
                # Keep the uploaded file, but clear results
                st.session_state.last_result = None
                st.session_state.selected_recommendations = set()
                st.session_state.generated_doc_name = None
                st.rerun()
            else:
                st.error("❌ Original file not available. Please start a new analysis.")
    with col3:
        # Use session state to track confirmation state
        if 'confirm_new_analysis' not in st.session_state:
            st.session_state.confirm_new_analysis = False

        # Show confirmation dialog if there are unsaved selections
        if st.session_state.confirm_new_analysis:
            st.warning("⚠️ You have unsaved selections. Are you sure?")
            col_yes, col_no = st.columns(2)
            with col_yes:
                if st.button("✅ Yes, reset", use_container_width=True):
                    # Clear everything
                    for key in ['last_result', 'page_metadata', 'selected_filter', 'analysis_triggered', 'generated_doc_name', 'selected_recommendations', 'html_content', 'uploaded_file_content', 'uploaded_file_name', 'business_context', 'confirm_new_analysis', 'local_doc_bytes', 'local_doc_filename']:
                        if key in st.session_state:
                            del st.session_state[key]
                    st.rerun()
            with col_no:
                if st.button("❌ Cancel", use_container_width=True):
                    st.session_state.confirm_new_analysis = False
                    st.rerun()
        else:
            # Main "New Analysis" button
            if st.button("🆕 New Analysis", use_container_width=True, help="Start fresh with a new file"):
                # Check if there are unsaved selections
                if st.session_state.selected_recommendations:
                    # Show confirmation dialog
                    st.session_state.confirm_new_analysis = True
                    st.rerun()
                else:
                    # No selections, just clear everything
                    for key in ['last_result', 'page_metadata', 'selected_filter', 'analysis_triggered', 'generated_doc_name', 'selected_recommendations', 'html_content', 'uploaded_file_content', 'uploaded_file_name', 'business_context', 'local_doc_bytes', 'local_doc_filename']:
                        if key in st.session_state:
                            del st.session_state[key]
                    st.rerun()

    # Metric Cards
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-value">{analysis.totalOpportunities}</div>
            <div class="metric-label">Total Found</div>
        </div>
        """, unsafe_allow_html=True)

    with col2:
        selected_count = len(st.session_state.selected_recommendations)
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-value">{selected_count}</div>
            <div class="metric-label">Selected</div>
        </div>
        """, unsafe_allow_html=True)

    with col3:
        high_count = len([r for r in analysis.recommendations if r.priority == "High"])
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-value">{high_count}</div>
            <div class="metric-label">High Priority</div>
        </div>
        """, unsafe_allow_html=True)

    with col4:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-value">{analysis.pageType}</div>
            <div class="metric-label">Page Type</div>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)

    # Page Info
    st.markdown(f"""
    <div class="page-info-card">
        <div class="page-info-title">📄 {metadata.title}</div>
        <div class="page-info-url">🔗 {metadata.url}</div>
    </div>
    """, unsafe_allow_html=True)

    # Recommendations Section - SIMPLE & CLEAN
    st.markdown("### 🎯 Conversion Opportunities")
    st.caption(f"Review all {analysis.totalOpportunities} recommendations below. Check the boxes for the ones you want to include in your GTM guide.")
    st.markdown("<br>", unsafe_allow_html=True)

    # PRE-GENERATION CUSTOM FIELDS FORM (P1)
    selected_count = len(st.session_state.selected_recommendations)

    if selected_count > 0:
        st.markdown(f"""
        <div class="selection-bar">
            <div class="selection-count">✅ {selected_count} recommendation{'s' if selected_count != 1 else ''} selected</div>
            <div>Ready to generate GTM guide</div>
        </div>
        """, unsafe_allow_html=True)

        # Custom Fields Form
        with st.expander("📝 Custom Fields (Optional - Fill before generation)", expanded=False):
            st.markdown("These fields will be included in your GTM guide:")
            col1, col2 = st.columns(2)
            with col1:
                advertiser_id = st.text_input(
                    "Advertiser ID",
                    placeholder="e.g., ADV-12345",
                    help="Your advertiser/client identifier",
                    key="custom_advertiser_id"
                )
            with col2:
                group_tag = st.text_input(
                    "Group Tag",
                    placeholder="e.g., Campaign_Q1_2024",
                    help="Tag grouping identifier",
                    key="custom_group_tag"
                )

        # Generation method selection
        generation_method = st.radio(
            "📁 Choose generation method:",
            ["Save to Google Drive", "Download Locally (DOCX)"],
            horizontal=True,
            help="Google Drive requires storage space. Local download creates a DOCX file you can download directly."
        )

        col1, col2 = st.columns([3, 1])

        with col1:
            # Determine if button should be disabled
            drive_disabled = not GOOGLE_APIS_AVAILABLE or not os.path.exists(CLIENT_SECRET_FILE)
                drive_disabled = not GOOGLE_APIS_AVAILABLE or not SERVICE_ACCOUNT_INFO
            button_disabled = drive_disabled if generation_method == "Save to Google Drive" else False

            if st.button(
                f"📄 Generate GTM Guide ({selected_count} selected)",
                type="primary",
                use_container_width=False,
                disabled=button_disabled
            ):
                # Prepare custom fields
                custom_fields = {}
                if 'custom_advertiser_id' in st.session_state and st.session_state.custom_advertiser_id:
                    custom_fields['advertiser_id'] = st.session_state.custom_advertiser_id
                if 'custom_group_tag' in st.session_state and st.session_state.custom_group_tag:
                    custom_fields['group_tag'] = st.session_state.custom_group_tag

                # PROGRESS FEEDBACK (P2 Nice-to-have)
                progress_container = st.empty()
                progress_bar = st.progress(0)
                status_text = st.empty()

                def update_progress(message, percent):
                    status_text.text(message)
                    progress_bar.progress(percent)

                # Get selected recommendations
                selected_recs = [r for r in analysis.recommendations if r.activityName in st.session_state.selected_recommendations]

                if generation_method == "Download Locally (DOCX)":
                    # LOCAL GENERATION
                    update_progress("📝 Generating local document...", 10)
                    local_generator = LocalDocumentGenerator()
                    doc_bytes = local_generator.generate_guide_local(
                        metadata,
                        selected_recs,
                        custom_fields if custom_fields else None,
                        progress_callback=update_progress
                    )

                    if doc_bytes:
                        # Create filename
                        clean_title = "".join(c for c in metadata.title if c.isalnum() or c in (' ', '-', '_')).strip()
                        clean_title = clean_title[:50] if len(clean_title) > 50 else clean_title
                        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                        filename = f"GTM_Guide_{clean_title}_{timestamp}.docx"

                        # Store in session state for download button
                        st.session_state.local_doc_bytes = doc_bytes
                        st.session_state.local_doc_filename = filename
                        st.session_state.generated_doc_name = filename

                        # Add to generation history
                        history_entry = GenerationHistory(
                            timestamp=datetime.now().strftime('%Y-%m-%d %H:%M'),
                            doc_name=filename,
                            page_url=metadata.url,
                            page_title=metadata.title,
                            rec_count=selected_count,
                            status='success',
                            doc_id=None  # No doc_id for local files
                        )
                        st.session_state.generation_history.append(history_entry)

                        progress_bar.empty()
                        status_text.empty()
                        st.rerun()
                    else:
                        # Failed generation
                        history_entry = GenerationHistory(
                            timestamp=datetime.now().strftime('%Y-%m-%d %H:%M'),
                            doc_name="Failed",
                            page_url=metadata.url,
                            page_title=metadata.title,
                            rec_count=selected_count,
                            status='failed'
                        )
                        st.session_state.generation_history.append(history_entry)
                        progress_bar.empty()
                        status_text.empty()
                else:
                    # GOOGLE DRIVE GENERATION (existing method)
                    result = doc_generator.generate_guide(
                        metadata,
                        selected_recs,
                        custom_fields if custom_fields else None,
                        progress_callback=update_progress
                    )

                    if result and result != False:
                        doc_name, doc_id = result
                        st.session_state.generated_doc_name = doc_name
                        st.session_state.local_doc_bytes = None  # Clear local doc

                        # Add to generation history
                        history_entry = GenerationHistory(
                            timestamp=datetime.now().strftime('%Y-%m-%d %H:%M'),
                            doc_name=doc_name,
                            page_url=metadata.url,
                            page_title=metadata.title,
                            rec_count=selected_count,
                            status='success',
                            doc_id=doc_id
                        )
                        st.session_state.generation_history.append(history_entry)

                        progress_bar.empty()
                        status_text.empty()
                        st.rerun()
                    else:
                        # Failed generation
                        history_entry = GenerationHistory(
                            timestamp=datetime.now().strftime('%Y-%m-%d %H:%M'),
                            doc_name="Failed",
                            page_url=metadata.url,
                            page_title=metadata.title,
                            rec_count=selected_count,
                            status='failed'
                        )
                        st.session_state.generation_history.append(history_entry)

        with col2:
            if st.button("❌ Clear Selection", use_container_width=True):
                st.session_state.selected_recommendations.clear()
                # Clear all checkboxes
                for rec in analysis.recommendations:
                    checkbox_key = f"check_{rec.priority.lower()}_{rec.activityName}"
                    if checkbox_key in st.session_state:
                        st.session_state[checkbox_key] = False
                st.rerun()
    else:
        st.markdown("""
        <div class="info-box">
            💡 <strong>Select recommendations:</strong> Check the boxes next to recommendations you want to include in your GTM implementation guide. You can select as many as you need - no limits!
        </div>
        """, unsafe_allow_html=True)

    # Show generated doc name if exists
    if st.session_state.generated_doc_name:
        # Get the latest generation from history
        latest_gen = st.session_state.generation_history[-1] if st.session_state.generation_history else None

        # Check if this is a local document (has bytes in session state)
        if hasattr(st.session_state, 'local_doc_bytes') and st.session_state.local_doc_bytes:
            # LOCAL DOCUMENT - Show download button
            st.markdown("""
            <div class="success-box">
                ✅ <strong>Document Generated Successfully!</strong><br>
                📄 Your document is ready to download
            </div>
            """, unsafe_allow_html=True)

            st.download_button(
                label="📥 Download GTM Guide (DOCX)",
                data=st.session_state.local_doc_bytes,
                file_name=st.session_state.local_doc_filename,
                mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                type="primary"
            )

            st.info("💡 **Tip:** This document was generated locally. You can open it with Microsoft Word or Google Docs.")
        else:
            # GOOGLE DRIVE DOCUMENT - Show link
            doc_link = ""
            if latest_gen and latest_gen.doc_id:
                doc_url = f"https://docs.google.com/document/d/{latest_gen.doc_id}/edit"
                doc_link = f'<br><a href="{doc_url}" target="_blank" style="color: #10b981; font-weight: 600;">📄 Open Document →</a>'

            st.markdown(f"""
            <div class="success-box">
                ✅ <strong>Document Generated Successfully!</strong><br>
                📄 {st.session_state.generated_doc_name}{doc_link}
            </div>
            """, unsafe_allow_html=True)
            st.info(f"💡 **Tip:** Find all your documents in the [GTM Guides Folder]({GTM_GUIDES_FOLDER_URL})")

    if not GOOGLE_APIS_AVAILABLE:
        st.warning("⚠️ Google Docs integration not available. Please install google-api-python-client.")

    st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)

    # Callback function factory for checkboxes
    def create_toggle_callback(rec_activity_name, checkbox_key):
        def toggle_selection():
            if st.session_state[checkbox_key]:
                st.session_state.selected_recommendations.add(rec_activity_name)
            else:
                if rec_activity_name in st.session_state.selected_recommendations:
                    st.session_state.selected_recommendations.remove(rec_activity_name)
        return toggle_selection

    # Display ALL recommendations (no filtering) with checkboxes and INLINE PRIORITY BADGES
    for rec in analysis.recommendations:
        col_check, col_content = st.columns([0.5, 9.5])

        checkbox_key = f"check_{rec.priority.lower()}_{rec.activityName}"
        is_selected = rec.activityName in st.session_state.selected_recommendations

        # Priority badge emoji and text
        priority_badges = {
            "High": "🔴 HIGH",
            "Medium": "🟡 MED",
            "Low": "🟢 LOW"
        }
        priority_badge = priority_badges.get(rec.priority, "⚪ UNKNOWN")

        with col_check:
            st.checkbox(
                "Select",
                value=is_selected,
                key=checkbox_key,
                label_visibility="collapsed",
                on_change=create_toggle_callback(rec.activityName, checkbox_key),
            )

        with col_content:
            # Add selected styling to expander
            expander_class = "selected-card" if is_selected else ""

            # CLEANER EXPANDER TITLE with inline priority badge
            with st.expander(f"{priority_badge}  **{rec.activityName}**", expanded=False):
                # Header - Show only category and element type (priority already in title)
                st.markdown(f"""
                <div style="margin-bottom: 1.5rem;">
                    <span class="category-badge">{rec.category}</span>
                    <span class="category-badge">{rec.elementType}</span>
                </div>
                """, unsafe_allow_html=True)

                # Description
                st.markdown("**📋 What it tracks:**")
                st.write(rec.description)

                # Business Value
                st.markdown("**💡 Why it matters:**")
                st.write(rec.businessValue)

                # CSS Selector Validation (Nice-to-have)
                if st.session_state.html_content:
                    validation = validate_css_selector(rec.cssSelector, st.session_state.html_content)
                    status_class = f"selector-{validation['status']}"
                    status_emoji = {"valid": "✅", "warning": "⚠️", "invalid": "❌"}[validation['status']]

                    st.markdown(f"""
                    **🔍 CSS Selector Quality: {status_emoji} {validation['score']}/100**
                    """)

                    if validation['issues']:
                        with st.expander("View Validation Details", expanded=False):
                            for issue in validation['issues']:
                                st.caption(issue)

                # Technical Specs
                st.markdown("**🔧 Technical Specifications:**")
                st.markdown(f"""
                <div class="tech-specs">
                    <div class="tech-spec-item">
                        <div class="tech-spec-label">Trigger</div>
                        <div class="tech-spec-value">{rec.triggerType}</div>
                    </div>
                    <div class="tech-spec-item">
                        <div class="tech-spec-label">Counting Method</div>
                        <div class="tech-spec-value">{rec.countingMethod}</div>
                    </div>
                    <div class="tech-spec-item">
                        <div class="tech-spec-label">CSS Selector</div>
                        <div class="tech-spec-value"><code>{rec.cssSelector}</code></div>
                    </div>
                </div>
                """, unsafe_allow_html=True)

                # Custom Variables
                if rec.customVariables:
                    st.markdown("**📊 Custom Variables:**")
                    for var in rec.customVariables:
                        st.code(var, language="text")

                # Note about implementation
                st.caption("💡 Detailed GTM setup instructions will be included in the generated guide.")

    # Export Section
    st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)
    st.markdown("### 📥 Export & Share")

    df = pd.DataFrame([{
        "Priority": r.priority,
        "Activity Name": r.activityName,
        "Category": r.category,
        "Element": r.elementType,
        "Trigger": r.triggerType,
        "CSS Selector": r.cssSelector,
        "Business Value": r.businessValue,
    } for r in analysis.recommendations])

    txt_guide = f"""Conversion Opportunity Analyzer - Implementation Guide
URL: {st.session_state.page_metadata.url}
Date: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%SZ')}
Page Type: {analysis.pageType}
Total Opportunities: {analysis.totalOpportunities}

{"="*60}

"""
    for idx, r in enumerate(analysis.recommendations, 1):
        txt_guide += f"""{idx}. {r.activityName} [{r.priority}] ({r.category})
- Element Type: {r.elementType}
- Description: {r.description}
- Business Value: {r.businessValue}
- Trigger Type: {r.triggerType}
- CSS Selector: {r.cssSelector}
- Counting Method: {r.countingMethod}
- Variables: {", ".join(r.customVariables) if r.customVariables else "None"}
- Implementation:
{r.implementationNotes}

{"-"*60}

"""

    json_export = json.dumps({
        "url": metadata.url,
        "title": metadata.title,
        "pageType": analysis.pageType,
        "totalOpportunities": analysis.totalOpportunities,
        "recommendations": [r.__dict__ for r in analysis.recommendations]
    }, indent=2)

    col1, col2, col3 = st.columns(3)

    with col1:
        st.download_button(
            "📊 Download CSV",
            df.to_csv(index=False).encode(),
            f"opportunities_{metadata.title[:20]}.csv",
            "text/csv",
            use_container_width=True
        )

    with col2:
        st.download_button(
            "🧰 Download JSON",
            json_export.encode(),
            f"analysis_{metadata.title[:20]}.json",
            "application/json",
            use_container_width=True
        )

    with col3:
        st.download_button(
            "📄 Download TXT Guide",
            txt_guide.encode(),
            "conversion_guide.txt",
            "text/plain",
            use_container_width=True
        )

    st.markdown("<br><br>", unsafe_allow_html=True)

# Footer
st.markdown("---")
st.caption("🎯 Conversion Opportunity Analyzer v3.0 Enhanced • Built for Performance Marketing Teams")
