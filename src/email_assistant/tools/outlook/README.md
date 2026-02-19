# Outlook Integration Tools

Connect your email assistant to Microsoft Outlook and Microsoft Calendar APIs via Microsoft Graph.

---

## Graph

The `src/email_assistant/email_assistant_hitl_memory_outlook.py` graph is configured to use Outlook tools.

You simply need to complete the setup below to obtain the credentials needed to run the graph with your own Microsoft email account.

Supported accounts:
- Outlook.com
- Hotmail
- Microsoft 365
- Azure AD organizational accounts

---

# Setup Credentials

---

## 1. Create Azure App Registration

Go to:

https://portal.azure.com

Navigate to:

Azure Active Directory  
→ App registrations  
→ New registration  

Set:

- Name: `AI Email Assistant`
- Supported account types: Personal + Work/School (recommended)
- Redirect URI:
  ```
  http://localhost:8000/oauth/callback
  ```

Click **Register**

---

## 2. Copy Application IDs

After registering, copy:

- Application (client) ID
- Directory (tenant) ID

You will need both.

---

## 3. Create Client Secret

Navigate to:

Certificates & secrets  
→ New client secret  

Copy the **Value** immediately (NOT the Secret ID).

This is your:

```
OUTLOOK_CLIENT_SECRET
```

---

## 4. Add Microsoft Graph API Permissions

Go to:

API permissions  
→ Add a permission  
→ Microsoft Graph  
→ Delegated permissions  

Add:

Mail permissions:
- Mail.Read
- Mail.ReadWrite
- Mail.Send

Calendar permissions:
- Calendars.Read
- Calendars.ReadWrite

Click:

Grant admin consent

---

# 2. Set Up Authentication Files

Create secrets directory:

```bash
mkdir -p src/email_assistant/tools/outlook/.secrets
```

Create environment variables:

```bash
OUTLOOK_CLIENT_ID=your_client_id
OUTLOOK_TENANT_ID=your_tenant_id
OUTLOOK_CLIENT_SECRET=your_client_secret
OUTLOOK_REDIRECT_URI=http://localhost:8000/oauth/callback
```

---

## 3. Run Outlook Setup Script

```bash
python src/email_assistant/tools/outlook/setup_outlook.py
```

This will:

- Open a browser window
- Prompt Microsoft login
- Ask for permission consent
- Generate OAuth tokens
- Create `token.json` inside:

```
src/email_assistant/tools/outlook/.secrets/token.json
```

This token is used for Microsoft Graph API access.

---

# Use With A Local Deployment

---

## 1. Run LangGraph Locally

```bash
langgraph dev
```

Default URL:

```
http://127.0.0.1:2024
```

---

## 2. Run Outlook Ingestion Script

```bash
python src/email_assistant/tools/outlook/run_ingest.py \
  --email your@email.com \
  --minutes-since 1000

python src/email_assistant/tools/outlook/run_ingest.py --email you@outlook.com --minutes-since 1000  
```

Default behavior:

- Uses http://127.0.0.1:2024
- Uses graph: `email_assistant_hitl_memory_outlook`
- Fetches emails from last 1000 minutes

---

## Parameters

- `--graph-name` (default: "email_assistant_hitl_memory_outlook")
- `--email`
- `--minutes-since`
- `--url`
- `--rerun`
- `--early`
- `--include-read`
- `--skip-filters`
- `--mock`

---

# Troubleshooting

If emails are missing:

Increase timeframe:

```bash
--minutes-since 1000
```

Include read emails:

```bash
--include-read
```

Process everything:

```bash
--include-read --skip-filters --minutes-since 1000
```

---

# Connect to Agent Inbox

After ingestion:

https://dev.agentinbox.ai/

Use:

- Deployment URL: http://127.0.0.1:2024
- Assistant/Graph ID: email_assistant_hitl_memory_outlook
- Name: Graph Name

---

# Run A Hosted Deployment

---

## 1. Deploy to LangGraph Platform

1. Go to Deployments in LangSmith
2. Click New Deployment
3. Connect your repo
4. Add environment variables:

```
OPENAI_API_KEY
OUTLOOK_CLIENT_ID
OUTLOOK_TENANT_ID
OUTLOOK_CLIENT_SECRET
OUTLOOK_TOKEN
```

`OUTLOOK_TOKEN` = full JSON contents of `.secrets/token.json`

5. Submit
6. Copy API URL:

```
https://your-email-assistant-xxx.us.langgraph.app
```

---

## 2. Run Hosted Ingestion

```bash
python src/email_assistant/tools/outlook/run_ingest.py \
  --email you@example.com \
  --minutes-since 2440 \
  --include-read \
  --url https://your-email-assistant-xxx.us.langgraph.app
```

---

## 3. Setup Cron Job

```bash
python src/email_assistant/tools/outlook/setup_cron.py \
  --email you@example.com \
  --url https://your-email-assistant-xxx.us.langgraph.app
```

Parameters:

- `--email` (required)
- `--url` (required)
- `--minutes-since` (default: 60)
- `--schedule` (default: "*/10 * * * *")
- `--graph-name` (default: email_assistant_hitl_memory_outlook)
- `--include-read`

---

# How Outlook Ingestion Works

Outlook uses Microsoft Graph OData filters (not Gmail-style search queries).

---

## 1. CLI → Graph Filter

Examples:

`--minutes-since 1440`

Creates filter:

```
receivedDateTime ge TIMESTAMP
```

`--include-read`

Removes:

```
isRead eq false
```

Example request:

```
GET /me/messages?
$filter=receivedDateTime ge 2025-04-25T00:00:00Z and isRead eq false
```

---

## 2. Conversation Processing

For each message:

1. Retrieve `conversationId`
2. Fetch entire conversation
3. Sort by `receivedDateTime`
4. Apply filters
5. Process latest message

---

## 3. Default Filters

Default behavior:

- Only unread messages
- Not sent by you
- Latest message in conversation

`--skip-filters`:

- Processes all messages
- Includes sent messages
- Includes older thread messages
- Always uses latest message

`--include-read`:

- Includes read messages
- Still respects other filters unless `--skip-filters`

---

# Important Differences From Gmail

| Gmail | Outlook |
|-------|---------|
| Search-based API | OData filter-based API |
| after:timestamp | receivedDateTime ge |
| Thread ID | conversationId |
| Gmail query syntax | OData filter syntax |

---

# Microsoft Graph Limitations

- No Gmail-style search syntax
- Must use proper OData filters
- Some advanced search requires `$search`
- API throttling limits apply (429 responses)

---

# Graph Names

Gmail:
```
email_assistant_hitl_memory_gmail
```

Outlook:
```
email_assistant_hitl_memory_outlook
```

Both graphs:

- Same tool names
- Same filtering logic
- Same cron architecture
- Same deployment structure
- Provider backend swapped only
