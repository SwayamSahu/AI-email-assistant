#!/usr/bin/env python
#  src/email_assistant/tools/gmail/setup_gmail.py
"""Gmail API OAuth2 Authentication Setup Script.

This script sets up OAuth2 authentication for Gmail and Google Calendar APIs. It guides users
through the authentication flow and securely stores credentials for use by the email assistant.

WORKFLOW DIAGRAM:
═════════════════════════════════════════════════════════════════════════════
                        Gmail OAuth2 Authentication Setup
                        
    ┌──────────────────────────────────────────────────────────────┐
    │  1. CREATE .SECRETS DIRECTORY                                │
    │  ─────────────────────────────────────────────────────────   │
    │  • Create directory structure for storing credentials        │
    │  • If directory already exists, skip this step               │
    │  • This is where secrets and tokens will be stored           │
    └─────────────────────────┬──────────────────────────────────┘
                              │
                              ▼
    ┌──────────────────────────────────────────────────────────────┐
    │  2. VALIDATE CREDENTIALS FILE                                │
    │  ─────────────────────────────────────────────────────────   │
    │  • Check for .secrets/secrets.json (OAuth client ID)         │
    │  • This file must be downloaded from Google Cloud Console    │
    │  • Fail gracefully if file is missing with helpful message   │
    └─────────────────────────┬──────────────────────────────────┘
                              │
                              ▼
    ┌──────────────────────────────────────────────────────────────┐
    │  3. INITIATE OAuth2 FLOW                                     │
    │  ─────────────────────────────────────────────────────────   │
    │  • Request permissions for Gmail and Calendar APIs           │
    │  • Specify scopes: gmail.modify and calendar access          │
    │  • Create flow using client credentials                      │
    └─────────────────────────┬──────────────────────────────────┘
                              │
                              ▼
    ┌──────────────────────────────────────────────────────────────┐
    │  4. USER BROWSER AUTHENTICATION                              │
    │  ─────────────────────────────────────────────────────────   │
    │  • Open browser window for user to authorize access          │
    │  • User logs into Google account                             │
    │  • User grants permissions to email assistant                │
    │  • Browser redirects back to localhost:8080                  │
    └─────────────────────────┬──────────────────────────────────┘
                              │
                              ▼
    ┌──────────────────────────────────────────────────────────────┐
    │  5. STORE CREDENTIALS                                        │
    │  ─────────────────────────────────────────────────────────   │
    │  • Capture OAuth credentials from browser redirect           │
    │  • Extract token, refresh_token, client_id, etc.            │
    │  • Save to .secrets/token.json for future use               │
    │  • Credentials will be used by email assistant              │
    └─────────────────────────┬──────────────────────────────────┘
                              │
                              ▼
                   ✓ OAuth2 Authentication Complete!
                   Ready to use Gmail and Calendar APIs

═════════════════════════════════════════════════════════════════════════════

BEFORE YOU START:
─────────────────
1. Create a Google Cloud project (cloud.google.com/console)
2. Enable Gmail API and Google Calendar API
3. Create OAuth2 credentials (Desktop application)
4. Download the credentials JSON file
5. Save it as .secrets/secrets.json in this directory

WHAT THIS SCRIPT DOES:
──────────────────────
1. Creates .secrets directory for secure storage
2. Reads OAuth client credentials from .secrets/secrets.json
3. Opens your browser for you to authorize the email assistant
4. Receives the authorization code
5. Exchanges it for an access token and refresh token
6. Saves credentials to .secrets/token.json
7. These credentials are then used by:
   - Gmail API to fetch and send emails
   - Google Calendar API to check availability and schedule meetings

FILE LOCATIONS:
───────────────
- Credentials input: .secrets/secrets.json (you download this from Google)
- Token output: .secrets/token.json (created by this script)
- Token format: JSON with access_token, refresh_token, client_id, etc.

SECURITY NOTES:
───────────────
- tokens.json contains sensitive authentication credentials
- Add .secrets/ to .gitignore to prevent committing credentials
- Keep .secrets/secrets.json private (your OAuth credentials)
- Never share token.json or secrets.json with others
- Tokens can be revoked in Google Account Security settings

API PERMISSIONS REQUESTED:
──────────────────────────
1. gmail.modify: Full access to Gmail (send, read, modify emails)
2. calendar: Full access to Google Calendar (view and create events)

TROUBLESHOOTING:
────────────────
Q: "Client secrets file not found at .secrets/secrets.json"
A: Download OAuth credentials from Google Cloud Console and save as .secrets/secrets.json

Q: Browser doesn't open automatically
A: Manually open the URL shown in the terminal

Q: "Access denied" or "Invalid credentials"
A: Check that your Google Cloud project has Gmail API enabled

Q: "Redirect URI mismatch"
A: Ensure OAuth app is configured for "Desktop application" type
"""

"""
Setup script for Gmail API integration.

This script handles the OAuth flow for Gmail API access by:
1. Creating a .secrets directory if it doesn't exist
2. Using credentials from .secrets/secrets.json to authenticate
3. Opening a browser window for user authentication
4. Storing the access token in .secrets/token.json
"""

import os
import sys
import json
from pathlib import Path

# Add project root to sys.path for imports to work correctly
# This allows imports from the project structure to work regardless of where script is run
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../../")))

# Import required Google OAuth libraries
from google_auth_oauthlib.flow import InstalledAppFlow
from google.oauth2.credentials import Credentials

# ════════════════════════════════════════════════════════════════════════════
# GMAIL API OAUTH2 AUTHENTICATION SETUP
# ════════════════════════════════════════════════════════════════════════════

def main():
    """Run Gmail API OAuth2 authentication setup and store credentials.
    
    This function orchestrates the complete OAuth2 authentication flow:
    1. Creates secure storage directory (.secrets)
    2. Validates that OAuth credentials file exists
    3. Initiates OAuth2 flow with Google
    4. Opens browser for user authentication
    5. Captures authorization response
    6. Stores credentials for future use by email assistant
    
    The stored credentials will be used to authenticate API calls to:
    - Gmail API: Send and receive emails, access mail folders
    - Google Calendar API: Check availability and schedule meetings
    
    Returns:
        int: Exit code (0 for success, 1 for failure)
    """
    
    # ════════════════════════════════════════════════════════════════
    # STEP 1: Create .secrets Directory for Credential Storage
    # ════════════════════════════════════════════════════════════════
    
    # Determine the .secrets directory path relative to this script
    # This ensures credentials are stored in a consistent location
    secrets_dir = Path(__file__).parent.absolute() / ".secrets"
    
    # Create directory if it doesn't exist
    # parents=True allows creating parent directories if needed
    # exist_ok=True prevents error if directory already exists
    secrets_dir.mkdir(parents=True, exist_ok=True)
    
    # ════════════════════════════════════════════════════════════════
    # STEP 2: Validate OAuth Credentials File Exists
    # ════════════════════════════════════════════════════════════════
    
    # Check for secrets.json (OAuth client ID from Google Cloud Console)
    secrets_path = secrets_dir / "secrets.json"
    if not secrets_path.exists():
        print(f"Error: Client secrets file not found at {secrets_path}")
        print("\nTo fix this:")
        print("1. Go to https://console.cloud.google.com/")
        print("2. Create a new project or select existing one")
        print("3. Enable Gmail API and Google Calendar API")
        print("4. Create OAuth 2.0 credentials (Desktop application)")
        print("5. Download the JSON file")
        print(f"6. Save it as: {secrets_path}")
        return 1
    
    print("Starting Gmail API authentication flow...")
    print("A browser window will open for you to authorize access.")
    
    # ════════════════════════════════════════════════════════════════
    # STEP 3: Perform OAuth2 Authentication Flow
    # ════════════════════════════════════════════════════════════════
    
    # This will trigger the OAuth flow and create token.json
    try:
        # Define the OAuth scopes we need
        # Scopes determine what permissions the app requests
        SCOPES = [
            'https://www.googleapis.com/auth/gmail.modify',  # Full Gmail access
            'https://www.googleapis.com/auth/calendar'       # Full Calendar access
        ]
        
        # Load client secrets from the JSON file
        # This file contains your OAuth app credentials from Google Cloud Console
        with open(secrets_path, 'r') as f:
            client_config = json.load(f)
        
        # Create the OAuth2 flow using the client_secrets.json format
        # This prepares the authentication flow with your app credentials
        flow = InstalledAppFlow.from_client_secrets_file(
            str(secrets_path),
            SCOPES
        )
        
        # Run the OAuth flow with a local server listening on available port
        # This opens the browser for user to authenticate
        # port=0 means use any available port automatically
        # The browser will redirect back to localhost:PORT after authentication
        credentials = flow.run_local_server(port=0)
        
        # ════════════════════════════════════════════════════════════
        # STEP 4: Save Credentials for Future Use
        # ════════════════════════════════════════════════════════════
        
        # Save the credentials to token.json for use by the email assistant
        # This token will be used for all future API calls without re-authentication
        token_path = secrets_dir / "token.json"
        token_data = {
            'token': credentials.token,                      # Access token (expires periodically)
            'refresh_token': credentials.refresh_token,      # Used to refresh access token
            'token_uri': credentials.token_uri,              # Google OAuth token endpoint
            'client_id': credentials.client_id,              # Your OAuth app's client ID
            'client_secret': credentials.client_secret,      # Your OAuth app's secret
            'scopes': credentials.scopes,                    # Requested permissions
            'universe_domain': 'googleapis.com',             # Google's auth domain
            'account': '',                                    # Associated Google account
            'expiry': credentials.expiry.isoformat() + "Z"  # When the access token expires
        }
        
        # Write the token data to file for persistent storage
        with open(token_path, 'w') as token_file:
            json.dump(token_data, token_file)
        
        # ════════════════════════════════════════════════════════════
        # STEP 5: Confirm Success
        # ════════════════════════════════════════════════════════════
        
        print("\n✓ Authentication successful!")
        print(f"✓ Access token stored at {token_path}")
        print("\nYou can now use the email assistant with:")
        print("- Gmail API to send/receive emails")
        print("- Google Calendar API to schedule meetings")
        print("\nThe email assistant will automatically load credentials from:")
        print(f"- {token_path}")
        print(f"- Or from GMAIL_TOKEN environment variable")
        
        return 0
        
    except Exception as e:
        print(f"\n✗ Authentication failed: {str(e)}")
        print("\nCommon issues:")
        print("1. Make sure you have internet connection")
        print("2. Verify OAuth app is configured for 'Desktop application'")
        print("3. Check that Gmail API is enabled in Google Cloud Console")
        print("4. Try deleting .secrets/token.json and running again")
        return 1

# ════════════════════════════════════════════════════════════════════════════
# SCRIPT ENTRY POINT
# ════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    # Run the authentication setup
    # The exit code will be 0 for success, 1 for failure
    exit(main())