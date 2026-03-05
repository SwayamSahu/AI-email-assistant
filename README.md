
# AI Email Assistant (Gmail + Outlook)

> An AI-powered email and calendar automation assistant that integrates with Gmail or Outlook to triage emails, draft replies, schedule meetings, and continuously learn user preferences — with human approval control.

It works with:

* Gmail (Google Workspace)
* Outlook (Microsoft 365 / Azure AD)
* Calendar systems
* Enterprise email environments

---

# 🎯 What Problem Is It Solving?

## 1️⃣ Email Overload

Professionals receive:

* 50–300 emails per day
* 30–40% irrelevant emails
* Repetitive requests
* Constant meeting coordination

This causes:

* Productivity loss
* Decision fatigue
* Delayed responses
* Missed opportunities

---

## 2️⃣ Manual Scheduling Friction

Meeting scheduling typically involves:

* 5–10 back-and-forth emails
* Calendar checking
* Timezone confusion
* Double booking risk

---

## 3️⃣ Inconsistent Communication

Teams struggle with:

* Maintaining tone
* Following company response guidelines
* Applying policy consistently
* Handling repetitive customer emails

---

# 🚀 What Your Product Does

Your AI Email Assistant:

### ✔ Automatically reads new emails

### ✔ Classifies them (Respond / Ignore / Notify)

### ✔ Drafts contextual responses

### ✔ Schedules meetings automatically

### ✔ Checks calendar availability

### ✔ Learns user preferences over time

### ✔ Requires human approval (optional safety layer)

### ✔ Marks emails as read after processing

---

# 🧩 Core Capabilities

### 1️⃣ Smart Email Triage

Categorizes emails into:

* Respond
* Ignore
* Notify

This saves executives 30–50% of inbox review time.

---

### 2️⃣ AI-Generated Email Replies

* Context-aware
* Personalized
* Matches user tone preferences
* Learns from feedback

---

### 3️⃣ Meeting Scheduling Automation

* Checks availability
* Proposes time slots
* Sends invites
* Handles timezone logic

---

### 4️⃣ Human-in-the-Loop Control

* User can approve or modify responses
* Reinforces AI learning
* Prevents automation mistakes

---

### 5️⃣ Adaptive Memory System

The assistant learns:

* Tone preferences
* Calendar rules
* Triage patterns
* Common rejection behaviors

Over time it becomes personalized.

---

# 📍 Where Can It Be Used?

## 🏢 Enterprise

* Executives
* Sales teams
* Customer support
* HR
* Legal
* Operations

---

## 🧑‍💼 SMBs

* Founders
* Consultants
* Agencies
* Remote teams

---

## 🎓 Education

* Admissions teams
* Professors
* Administrative staff

---

## 🏥 Healthcare / Clinics

* Appointment coordination
* Patient inquiries

---

# ⏰ When Is It Most Valuable?

* High email volume roles
* Meeting-heavy roles
* Customer-facing teams
* Global teams (timezone complexity)
* Fast-growing startups
* Enterprises scaling support

---

# 🛠 How It Works (High-Level)

1. Connect via OAuth (Google or Microsoft)
2. Monitor inbox
3. Run AI triage
4. Draft response or schedule meeting
5. Ask for approval (optional)
6. Send email
7. Learn from outcome

---

# 💼 Main Business Use Cases

## 🔹 1. Executive Assistant Replacement

Acts as a digital EA for:

* Email sorting
* Scheduling
* Drafting replies

---

## 🔹 2. Sales Automation

* Respond to inbound leads
* Schedule demos
* Handle common objections
* Follow up automatically

---

## 🔹 3. Customer Support Pre-Processing

* Draft support replies
* Classify tickets
* Escalate important issues

---

## 🔹 4. Recruiting Automation

* Schedule interviews
* Respond to applicants
* Handle repetitive candidate queries

---

## 🔹 5. Internal Communication Optimization

* Summarize long threads
* Draft structured responses
* Enforce tone consistency

---

# 📊 Business Impact

Typical outcomes:

* ⏱ 30–60% reduction in inbox management time
* 📅 70% faster meeting scheduling
* 📈 Faster lead response time
* 💬 More consistent brand communication
* 🧠 Reduced cognitive load for professionals

---

# 🏗 Strategic Value

This is not just an automation tool.

It is:

> A personalized AI layer on top of enterprise email infrastructure.

It becomes:

* A productivity multiplier
* A workflow orchestrator
* A scalable digital assistant
* A competitive advantage

---

# 🔐 Security & Enterprise Readiness

* Uses OAuth authentication
* No password storage
* Microsoft Graph / Google APIs
* Can be deployed internally
* Human approval layer
* Data remains within organization

---

# 🧭 Future Expansion Potential

* CRM integration (Salesforce, HubSpot)
* Slack integration
* Auto follow-ups
* Email summarization
* Sentiment detection
* Multi-account management
* Organization-wide memory

![overview](notebooks/img/overview.png)

## Environment Setup 

### Python Version

* Ensure you're using Python 3.11 or later. 
* This version is required for optimal compatibility with LangGraph. 

```shell
python3 --version
```

### API Keys

* If you don't have an OpenAI API key, you can sign up [here](https://openai.com/index/openai-api/).
* Sign up for LangSmith [here](https://smith.langchain.com/).
* Generate a LangSmith API key.

### Set Environment Variables

* Create a `.env` file in the root directory:
```shell
# Copy the .env.example file to .env
cp .env.example .env
```

* Edit the `.env` file with the following:
```shell
LANGSMITH_API_KEY=your_langsmith_api_key
LANGSMITH_TRACING=true
LANGSMITH_PROJECT="interrupt-workshop"
OPENAI_API_KEY=your_openai_api_key
```

* You can also set the environment variables in your terminal:
```shell
export LANGSMITH_API_KEY=your_langsmith_api_key
export LANGSMITH_TRACING=true
export OPENAI_API_KEY=your_openai_api_key
```

### Package Installation

**Recommended: Using uv (faster and more reliable)**

```shell
# Install uv if you haven't already
pip install uv

# Install the package with development dependencies
uv sync --extra dev

# Activate the virtual environment
source .venv/bin/activate
```

**Alternative: Using pip**

```shell
$ python3 -m venv .venv
$ source .venv/bin/activate
# Ensure you have a recent version of pip (required for editable installs with pyproject.toml)
$ python3 -m pip install --upgrade pip
# Install the package in editable mode
$ pip install -e .
```

> **⚠️ IMPORTANT**: Do not skip the package installation step! This editable install is **required** for the notebooks to work correctly. The package is installed as `interrupt_workshop` with import name `email_assistant`, allowing you to import from anywhere with `from email_assistant import ...`

## Structure 

### Gmail Integration and Deployment

Set up Google API credentials following the instructions in [Gmail Tools README](src/email_assistant/tools/gmail/README.md).

The README also explains how to deploy the graph to LangGraph Platform.

The full implementation of the Gmail integration is in [src/email_assistant/email_assistant_hitl_memory_gmail.py](/src/email_assistant/email_assistant_hitl_memory_gmail.py).

## Running Tests

The repository includes an automated test suite to evaluate the email assistant. 

Tests verify correct tool usage and response quality using LangSmith for tracking.

### Running Tests with [run_all_tests.py](/tests/run_all_tests.py)

```shell
python tests/run_all_tests.py
```

### Test Results

Test results are logged to LangSmith under the project name specified in your `.env` file (`LANGSMITH_PROJECT`). This provides:
- Visual inspection of agent traces
- Detailed evaluation metrics
- Comparison of different agent implementations


## Future Extensions

Add [LangMem](https://langchain-ai.github.io/langmem/) to manage memories:
* Manage a collection of background memories. 
* Add memory tools that can look up facts in the background memories.


# AI-email-assistant

<img width="1511" height="888" alt="image" src="https://github.com/user-attachments/assets/f6920494-8161-4cec-92f5-b2a66da5ccb0" />

<img width="1511" height="899" alt="image" src="https://github.com/user-attachments/assets/d963ac07-4b08-4015-84ec-44c1d35e1151" />

<img width="1511" height="543" alt="image" src="https://github.com/user-attachments/assets/23106440-e566-449c-81d2-f50af3ca7ebd" />

<img width="1511" height="507" alt="image" src="https://github.com/user-attachments/assets/f855edac-a0c0-4f58-a6cd-c6d844285344" />

<img width="1511" height="902" alt="image" src="https://github.com/user-attachments/assets/55a1b087-4d3a-4c85-adeb-be83031b067d" />

<img width="1511" height="560" alt="image" src="https://github.com/user-attachments/assets/0c8deadf-4e47-4214-b286-9cf3321e713b" />

<img width="1511" height="899" alt="image" src="https://github.com/user-attachments/assets/be78c191-526d-4a64-a774-80d0905259cb" />

<img width="1511" height="826" alt="image" src="https://github.com/user-attachments/assets/81a8a3f0-4f18-4265-a951-e92d609e26bf" />

<img width="1511" height="883" alt="image" src="https://github.com/user-attachments/assets/b1d05b11-b1f8-49ec-ba2a-f6e404082cdf" />

<img width="1511" height="883" alt="image" src="https://github.com/user-attachments/assets/95c04bde-bba5-45ba-8c92-5e61fffa21a1" />

<img width="1511" height="883" alt="image" src="https://github.com/user-attachments/assets/3a04056d-45da-43f5-9761-35dd025f382a" />

<img width="1511" height="902" alt="image" src="https://github.com/user-attachments/assets/a4e27bc5-c2fa-4270-b175-6384a6f43817" />

Easily Trace errors in nodes and workflows with LangSmith

<img width="1501" height="897" alt="image" src="https://github.com/user-attachments/assets/f1dada56-6e89-4bbb-a6d2-807ed7be1bfb" />

<img width="376" height="825" alt="image" src="https://github.com/user-attachments/assets/b7c49105-5a10-4365-a975-33964ef342be" />




















