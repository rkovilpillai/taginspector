# Tag Inspector

A Python tool for inspecting and analyzing Google Tag Manager (GTM) implementations across websites. This tool helps you validate and monitor GTM tags, triggers, and variables across different pages and environments.

## Features

- Secure authentication using Google Service Account

## Prerequisites

- Service Account credentials with access to Google Drive and Docs APIs

## Installation

1. Clone the repository:
```bash
git clone https://github.com/rkovilpillai/taginspector.git
cd taginspector
```

2. Install required dependencies:
```bash
pip install -r requirements.txt
```

3. Set up Google Service Account:
   - Go to [Google Cloud Console](https://console.cloud.google.com)
   - Enable the GTM API
   - Create a Service Account
   - Download the JSON key file
   - Add the service account credentials to your Streamlit secrets
   - Share the Google Drive folder with the service account email

4. Configure Streamlit secrets:
   Create `.streamlit/secrets.toml` with:
   ```toml
   [openai]
   api_key = "your-openai-api-key"

   [supabase]
   url = "your-supabase-url"
   key = "your-supabase-key"

   [google]
   template_document_id = "your-template-doc-id"
   target_folder_id = "your-target-folder-id"
   service_account_info = { type = "service_account", project_id = "your-project-id", ... }
   ```
## Usage

Run the script with your GTM container ID:
- Store service account key securely
```

The tool will:
1. Authenticate with Google (first time only)
2. Fetch container data
3. Analyze the implementation
4. Generate a report of findings

## Security Notes

- Never commit `token.pickle` or any OAuth credentials to the repository
- Keep your credentials secure and use environment variables when possible
- Regularly rotate your access tokens
