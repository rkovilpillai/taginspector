# Tag Inspector

A Python tool for inspecting and analyzing Google Tag Manager (GTM) implementations across websites. This tool helps you validate and monitor GTM tags, triggers, and variables across different pages and environments.

## Features

- Fetch and analyze GTM container data
- Inspect GTM tags, triggers, and variables
- Validate tag implementations
- Track changes and modifications in GTM setup
- Export analysis results

## Prerequisites

- Python 3.6 or higher
- Google Cloud Project with GTM API enabled
- OAuth 2.0 credentials for Google API access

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

3. Set up Google OAuth credentials:
   - Go to [Google Cloud Console](https://console.cloud.google.com)
   - Enable the GTM API
   - Create OAuth 2.0 credentials
   - Download the credentials and save them securely
   - On first run, you'll be prompted to authenticate

## Usage

Run the script with your GTM container ID:

```bash
python gtag.py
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
