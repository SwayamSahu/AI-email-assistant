#!/usr/bin/env python
#  src/email_assistant/tools/outlook/setup_outlook.py
"""Outlook API OAuth2 Authentication Setup Script.

This script sets up OAuth2 authentication for Outlook and Microsoft Calendar APIs. It guides users
through the authentication flow and securely stores credentials for use by the email assistant.

WORKFLOW DIAGRAM:
═════════════════════════════════════════════════════════════════════════════
                        Outlook OAuth2 Authentication Setup
                        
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
    │  • This file must be downloaded from Azure AD                │
    │  • Fail gracefully if file is missing with helpful message   │
    └─────────────────────────┬──────────────────────────────────┘
                              │
                              ▼
    ┌──────────────────────────────────────────────────────────────┐
    │  3. INITIATE OAuth2 FLOW                                     │
    │  ─────────────────────────────────────────────────────────   │
    │  • Request permissions for Outlook and Calendar APIs         │
    │  • Specify scopes: Mail.ReadWrite, Mail.Send, Calendars.ReadWrite, offline_access │
    │  • Create flow using client credentials                      │
    └─────────────────────────┬──────────────────────────────────┘
                              │
                              ▼
    ┌──────────────────────────────────────────────────────────────┐
    │  4. USER BROWSER AUTHENTICATION                              │
    │  ─────────────────────────────────────────────────────────   │
    │  • Print URL and code for user to authorize access           │
    │  • User logs into Microsoft account                          │
    │  • User grants permissions to email assistant                │
    │  • Authentication completes automatically                    │
    └─────────────────────────┬──────────────────────────────────┘
                              │
                              ▼
    ┌──────────────────────────────────────────────────────────────┐
    │  5. STORE CREDENTIALS                                        │
    │  ─────────────────────────────────────────────────────────   │
    │  • Capture OAuth credentials from authentication             │
    │  • Extract token, refresh_token, client_id, etc.             │
    │  • Save to .secrets/token.json for future use                │
    │  • Credentials will be used by email assistant               │
    └─────────────────────────┬──────────────────────────────────┘
                              │
                              ▼
                   ✓ OAuth2 Authentication Complete!
                   Ready to use Outlook and Calendar APIs

═════════════════════════════════════════════════════════════════════════════

BEFORE YOU START:
─────────────────
1. Create an Azure AD app (portal.azure.com)
2. Add API permissions: Microsoft Graph delegated (Mail.ReadWrite, Mail.Send, Calendars.ReadWrite, offline_access)
3. Set app as "Public client" (mobile/desktop)
4. Note Client ID and Tenant ID
5. Save as .secrets/secrets.json: {"client_id": "...", "tenant_id": "..."}

WHAT THIS SCRIPT DOES:
──────────────────────
1. Creates .secrets directory for secure storage
2. Reads OAuth client credentials from .secrets/secrets.json or env
3. Initiates device code flow (prints URL/code)
4. Waits for user authentication
5. Receives access/refresh tokens
6. Saves credentials to .secrets/token.json
7. These credentials are then used by:
   - Outlook API to fetch and send emails
   - Microsoft Calendar API to check availability and schedule meetings

FILE LOCATIONS:
───────────────
- Credentials input: .secrets/secrets.json (Client ID/Tenant ID from Azure)
- Token output: .secrets/token.json (created by this script)
- Token format: JSON with access_token, refresh_token, expires_at, etc.

SECURITY NOTES:
───────────────
- token.json contains sensitive authentication credentials
- Add .secrets/ to .gitignore to prevent committing credentials
- Keep .secrets/secrets.json private (your OAuth credentials)
- Never share token.json or secrets.json with others
- Tokens can be revoked in Azure AD app settings

API PERMISSIONS REQUESTED:
──────────────────────────
1. Mail.ReadWrite: Full access to Outlook Mail (send, read, modify emails)
2. Mail.Send: Send emails
3. Calendars.ReadWrite: Full access to Outlook Calendar (view and create events)
4. offline_access: Refresh tokens for long-term access

TROUBLESHOOTING:
────────────────
Q: "Client secrets file not found at .secrets/secrets.json"
A: Create JSON with {"client_id": "...", "tenant_id": "..."} from Azure AD

Q: "Failed to create device flow"
A: Check Client ID/Tenant ID are correct and app is public client

Q: "Authentication failed"
A: Ensure API permissions are granted and consented

Q: "Redirect URI mismatch" (not applicable for device code)
A: Device flow doesn't use redirects; ensure app type is correct
"""

"""
Setup script for Outlook API integration.

This script handles the OAuth flow for Outlook API access by:
1. Creating a .secrets directory if it doesn't exist
2. Using credentials from .secrets/secrets.json or env to authenticate
3. Initiating device code flow (print URL/code for browser auth)
4. Storing the access token in .secrets/token.json
"""

import os
import sys
import json
from pathlib import Path
import time
import msal
from dotenv import load_dotenv

load_dotenv()

# Add project root to sys.path for imports to work correctly
# This allows imports from the project structure to work regardless of where script is run
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../../")))

# ════════════════════════════════════════════════════════════════════════════
# OUTLOOK API OAUTH2 AUTHENTICATION SETUP
# ════════════════════════════════════════════════════════════════════════════

def main():
    """Run Outlook API OAuth2 authentication setup and store credentials.
    
    This function orchestrates the complete OAuth2 authentication flow:
    1. Creates secure storage directory (.secrets)
    2. Validates that OAuth credentials file exists or env vars
    3. Initiates OAuth2 flow with Microsoft
    4. Prints URL/code for user authentication in browser
    5. Captures authorization response
    6. Stores credentials for future use by email assistant
    
    The stored credentials will be used to authenticate API calls to:
    - Outlook API: Send and receive emails, access mail folders
    - Microsoft Calendar API: Check availability and schedule meetings
    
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
    # STEP 2: Validate OAuth Credentials File Exists or Env Vars
    # ════════════════════════════════════════════════════════════════
    
    # Check for secrets.json (OAuth client ID from Azure AD)
    secrets_path = secrets_dir / "secrets.json"
    client_id = os.getenv("OUTLOOK_CLIENT_ID")
    tenant_id = os.getenv("OUTLOOK_TENANT_ID")
    
    if not client_id or not tenant_id:
        if secrets_path.exists():
            try:
                with open(secrets_path, 'r') as f:
                    secrets = json.load(f)
                client_id = secrets.get("client_id")
                tenant_id = secrets.get("tenant_id")
            except Exception as e:
                print(f"Error reading {secrets_path}: {str(e)}")
        
    if not client_id or not tenant_id:
        print(f"Error: Client secrets not found. Set OUTLOOK_CLIENT_ID and OUTLOOK_TENANT_ID env vars")
        print(f"or create {secrets_path} with {{'client_id': '...', 'tenant_id': '...'}}")
        print("\nTo fix this:")
        print("1. Go to https://portal.azure.com/")
        print("2. Create/Register a new app in Azure AD")
        print("3. Add API permissions: Microsoft Graph delegated")
        print("4. Set as public client (mobile/desktop)")
        print("5. Note Client ID and Tenant ID")
        print(f"6. Save as env vars or in {secrets_path}")
        return 1
    
    print("Starting Outlook API authentication flow...")
    print("Follow the instructions to authorize access.")
    
    # ════════════════════════════════════════════════════════════════
    # STEP 3: Perform OAuth2 Authentication Flow
    # ════════════════════════════════════════════════════════════════
    
    # This will trigger the OAuth flow and create token.json
    try:
        # Define the OAuth scopes we need
        # Scopes determine what permissions the app requests
        SCOPES = [
            "Mail.ReadWrite",
            "Mail.Send",
            "Calendars.ReadWrite",
        ]
        
        # Authority URL for Microsoft login
        AUTHORITY = f"https://login.microsoftonline.com/{tenant_id}"
        
        # Create the OAuth2 app using MSAL
        # This prepares the authentication flow with your app credentials
        app = msal.PublicClientApplication(
            client_id,
            authority=AUTHORITY
        )
        
        # Initiate device code flow (CLI-friendly, no web server needed)
        # This generates a code and URL for user to authenticate in browser
        flow = app.initiate_device_flow(scopes=SCOPES)
        
        if "user_code" not in flow:
            print("Failed to initiate device flow")
            print(json.dumps(flow, indent=2))
            return 1
        
        print("\nGo to:", flow["verification_uri"])
        print("Enter code:", flow["user_code"])
        print("Waiting for authentication...\n")
        
        result = app.acquire_token_by_device_flow(flow)
        
        if "access_token" not in result:
            print("Authentication failed")
            print(json.dumps(result, indent=2))
            return 1
        
        # ════════════════════════════════════════════════════════════
        # STEP 4: Save Credentials for Future Use
        # ════════════════════════════════════════════════════════════
        
        # Save the credentials to token.json for use by the email assistant
        # This token will be used for all future API calls without re-authentication
        token_path = secrets_dir / "token.json"
        expires_at = int(time.time()) + result["expires_in"]
        token_data = {
            'access_token': result["access_token"],          # Access token (expires periodically)
            'refresh_token': result.get("refresh_token"),    # Used to refresh access token
            'token_uri': "https://login.microsoftonline.com/common/oauth2/v2.0/token",  # Microsoft OAuth token endpoint
            'client_id': client_id,                          # Your OAuth app's client ID
            'tenant_id': tenant_id,                          # Your Azure AD tenant ID
            'scopes': result.get("scope"),                   # Requested permissions
            'account': '',                                    # Associated Microsoft account
            'expires_at': expires_at,                        # When the access token expires (Unix timestamp)
            'expires_in': result["expires_in"]               # Expiration in seconds
        }
        
        # Write the token data to file for persistent storage
        with open(token_path, 'w') as token_file:
            json.dump(token_data, token_file, indent=2)
        
        # ════════════════════════════════════════════════════════════
        # STEP 5: Confirm Success
        # ════════════════════════════════════════════════════════════
        
        print("\n✓ Authentication successful!")
        print(f"✓ Access token stored at {token_path}")
        print("\nYou can now use the email assistant with:")
        print("- Outlook API to send/receive emails")
        print("- Microsoft Calendar API to schedule meetings")
        print("\nThe email assistant will automatically load credentials from:")
        print(f"- {token_path}")
        print(f"- Or from OUTLOOK_TOKEN environment variable")
        
        return 0
        
    except Exception as e:
        print(f"\n✗ Authentication failed: {str(e)}")
        print("\nCommon issues:")
        print("1. Make sure you have internet connection")
        print("2. Verify Azure AD app is configured as public client")
        print("3. Check that API permissions are granted and consented")
        print("4. Try deleting .secrets/token.json and running again")
        return 1

# ════════════════════════════════════════════════════════════════════════════
# SCRIPT ENTRY POINT
# ════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    # Run the authentication setup
    # The exit code will be 0 for success, 1 for failure
    exit(main())