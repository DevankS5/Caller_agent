# Voice Agent Run And Call Guide

This guide explains how to run the `voice-agent` project and start an outbound phone call.

The important point: this project does not need a separate `make_call.py` file. Calls are started from the dashboard or the `/api/call` endpoint. The backend dispatches a LiveKit job, then `agent.py` receives that job and dials the phone number through the configured SIP trunk.

## 1. Project Folder

Open PowerShell and go to the project folder:

```powershell
cd "C:\Users\devan\Downloads\Orygin\voice-agent"
```

All commands below should be run from this folder unless stated otherwise.

## 2. What This Project Runs

The project has two main Python processes:

1. FastAPI dashboard/backend:
   - File: `server.py`
   - Runs the web dashboard at `http://localhost:8000`
   - Exposes the call endpoint: `POST /api/call`

2. LiveKit agent worker:
   - File: `agent.py`
   - Registers as the LiveKit agent named `outbound-caller`
   - Receives dispatch jobs from the backend
   - Dials the phone number using `OUTBOUND_TRUNK_ID`

Both must be running for calls to work.

## 3. Requirements

Install these before running the project:

- Python 3.10 or newer
- A LiveKit Cloud project
- A configured outbound SIP trunk in LiveKit
- Twilio or another SIP provider connected to that trunk
- Google/Gemini API key
- MongoDB connection string

Check Python:

```powershell
python --version
```

If `python` does not work, try:

```powershell
py --version
```

## 4. Create And Activate A Virtual Environment

Create a virtual environment:

```powershell
python -m venv .venv
```

Activate it:

```powershell
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks activation, run this once:

```powershell
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```

Then activate again:

```powershell
.\.venv\Scripts\Activate.ps1
```

You should see `(.venv)` at the start of the terminal line.

## 5. Install Dependencies

Upgrade pip:

```powershell
python -m pip install --upgrade pip
```

Install the project packages:

```powershell
pip install -r requirements.txt
```

## 6. Configure `.env`

The project reads settings from the `.env` file in the project root.

Do not share `.env` publicly. It contains real API keys and passwords. If another person needs to run this project, send credentials through a secure private channel or let them create their own keys.

Required variables for normal outbound calling:

```env
LIVEKIT_URL=
LIVEKIT_API_KEY=
LIVEKIT_API_SECRET=

GOOGLE_API_KEY=
GEMINI_MODEL=
GEMINI_TTS_VOICE=
USE_GEMINI_REALTIME=

OUTBOUND_TRUNK_ID=
TWILIO_ACCOUNT_SID=
TWILIO_AUTH_TOKEN=
TWILIO_FROM_NUMBER=
TWILIO_SIP_DOMAIN=

MONGODB_URI=
MONGODB_DB=
```

Optional variables:

```env
DEFAULT_TRANSFER_NUMBER=
DEEPGRAM_API_KEY=

S3_ACCESS_KEY_ID=
S3_SECRET_ACCESS_KEY=
S3_ENDPOINT_URL=
S3_REGION=
S3_BUCKET=

CALCOM_API_KEY=
CALCOM_EVENT_TYPE_ID=
CALCOM_TIMEZONE=
```

Important notes:

- Phone calls require `OUTBOUND_TRUNK_ID`.
- The phone number must be in E.164 format, for example `+919876543210` or `+14155552671`.
- `LIVEKIT_API_SECRET` must match the same LiveKit project as `LIVEKIT_URL`.
- `OUTBOUND_TRUNK_ID` must exist in that same LiveKit project.
- MongoDB must be reachable because the dashboard stores settings, calls, logs, profiles, and campaigns.

## 7. Start The Backend Dashboard

Open Terminal 1.

Go to the project folder:

```powershell
cd "C:\Users\devan\Downloads\Orygin\voice-agent"
```

Activate the virtual environment:

```powershell
.\.venv\Scripts\Activate.ps1
```

Start the FastAPI server:

```powershell
python -m uvicorn server:app --host 0.0.0.0 --port 8000
```

Expected result:

```text
Uvicorn running on http://0.0.0.0:8000
```

Keep this terminal open.

## 8. Start The LiveKit Agent Worker

Open Terminal 2.

Go to the project folder:

```powershell
cd "C:\Users\devan\Downloads\Orygin\voice-agent"
```

Activate the virtual environment:

```powershell
.\.venv\Scripts\Activate.ps1
```

Start the LiveKit worker:

```powershell
python agent.py start
```

Keep this terminal open.

This worker must be running before you dispatch a call. The backend creates the dispatch job, but the worker is what receives the job and actually places the phone call.

## 9. Open The Dashboard

Open this URL in a browser:

```text
http://localhost:8000
```

Use the dashboard to make calls, view logs, update settings, create agent profiles, and review call history.

## 10. Start A Single Outbound Call From The Dashboard

In the dashboard:

1. Open the `Single Call` section.
2. Enter the phone number in E.164 format.
   - Correct: `+919876543210`
   - Incorrect: `9876543210`
3. Fill in:
   - Lead name
   - Business name
   - Service type
4. Select an agent profile, or leave it as `Global default`.
5. Optional: enable custom prompt for this call.
6. Click `Dispatch Call`.

Expected behavior:

1. The dashboard sends a request to `/api/call`.
2. `server.py` creates a LiveKit room.
3. `server.py` dispatches the `outbound-caller` agent.
4. `agent.py` receives the job metadata.
5. `agent.py` reads the phone number.
6. `agent.py` dials through the SIP trunk using `OUTBOUND_TRUNK_ID`.
7. When the person answers, the AI voice session starts.

## 11. Start A Call Directly From PowerShell

You can also start a call without the browser by calling the API directly.

Make sure both Terminal 1 and Terminal 2 are already running.

Open a third PowerShell terminal and run:

```powershell
$body = @{
  phone = "+91XXXXXXXXXX"
  lead_name = "Test Lead"
  business_name = "Test Business"
  service_type = "appointment booking"
} | ConvertTo-Json

Invoke-RestMethod `
  -Uri "http://localhost:8000/api/call" `
  -Method Post `
  -ContentType "application/json" `
  -Body $body
```

Replace `+91XXXXXXXXXX` with the real phone number.

Expected response:

```text
status : dispatched
room   : call-...
phone  : +91XXXXXXXXXX
```

## 12. How The Call Works Internally

The call flow is:

```text
Dashboard or API
    -> POST /api/call
    -> server.py creates a LiveKit room
    -> server.py creates an agent dispatch for outbound-caller
    -> agent.py receives the dispatch
    -> agent.py reads phone_number from metadata
    -> agent.py calls LiveKit SIP create_sip_participant
    -> LiveKit uses OUTBOUND_TRUNK_ID
    -> SIP provider dials the real phone number
    -> AI voice session starts after the call is answered
```

That is why this project can work without `make_call.py`.

`make_call.py` in another project is only a command-line helper. In this project, the dashboard and `/api/call` endpoint perform that job.

## 13. Batch Calls

The dashboard also has a `Batch Call` section.

Use a CSV file with headers like:

```csv
phone,lead_name,business_name,service_type
+919876543210,Rahul,ABC Clinic,dental appointment
+919812345678,Priya,ABC Clinic,dental appointment
```

Steps:

1. Open `Batch Call`.
2. Upload the CSV file.
3. Set delay between calls in seconds.
4. Click `Parse CSV`.
5. Review the preview.
6. Click `Start Batch`.

The dashboard sends one `/api/call` request per contact.

## 14. Campaign Calls

The dashboard also supports scheduled campaigns.

Campaigns are useful when you want calls to run:

- Once
- Daily
- Weekdays

For campaigns to work, the FastAPI server must stay running because the scheduler runs inside `server.py`.

The LiveKit worker must also stay running because it handles the actual call jobs.

## 15. What To Watch In The Logs

Backend terminal should show that the call was dispatched.

Agent terminal should show messages like:

```text
Job started
Call job received
Connected to LiveKit room
Dialing +91XXXXXXXXXX via SIP trunk
Call ANSWERED
Agent session started
```

If the call does not ring, check the agent terminal first. The actual SIP dial happens in `agent.py`.

## 16. Common Problems And Fixes

### Problem: Dashboard opens but call does not happen

Check that Terminal 2 is running:

```powershell
python agent.py start
```

The server can dispatch a job, but the worker must be online to handle it.

### Problem: `OUTBOUND_TRUNK_ID not set`

Fix the `.env` file:

```env
OUTBOUND_TRUNK_ID=your_livekit_sip_trunk_id
```

Restart both terminals after changing `.env`.

### Problem: Phone number rejected

Use E.164 format:

```text
+countrycode number
```

Example:

```text
+919876543210
```

Do not use spaces, dashes, or a local number without country code.

### Problem: Port 8000 is already in use

Find the process:

```powershell
Get-NetTCPConnection -LocalPort 8000 -State Listen | Select-Object OwningProcess
```

Stop it:

```powershell
Stop-Process -Id <PID>
```

Then start the backend again.

### Problem: LiveKit credentials error

Check:

```env
LIVEKIT_URL=
LIVEKIT_API_KEY=
LIVEKIT_API_SECRET=
```

All three must belong to the same LiveKit project.

### Problem: SIP trunk error or call never rings

Check:

- `OUTBOUND_TRUNK_ID` is correct.
- The trunk exists in the same LiveKit project.
- The SIP provider account is active.
- The SIP provider allows outbound calling to the target country.
- The destination number is valid and includes country code.

### Problem: AI does not speak after the call connects

Check:

- `GOOGLE_API_KEY` is valid.
- `GEMINI_MODEL` is available.
- `USE_GEMINI_REALTIME=true` if using Gemini Live.
- The agent terminal has no plugin import errors.

Restart the agent after changing any AI-related environment variables.

## 17. Clean Shutdown

To stop the project:

1. Go to the backend terminal and press `Ctrl+C`.
2. Go to the agent terminal and press `Ctrl+C`.

Start both again when you want to make calls.

## 18. Quick Start Summary

Terminal 1:

```powershell
cd "C:\Users\devan\Downloads\Orygin\voice-agent"
.\.venv\Scripts\Activate.ps1
python -m uvicorn server:app --host 0.0.0.0 --port 8000
```

Terminal 2:

```powershell
cd "C:\Users\devan\Downloads\Orygin\voice-agent"
.\.venv\Scripts\Activate.ps1
python agent.py start
```

Browser:

```text
http://localhost:8000
```

Then open `Single Call`, enter a phone number like `+919876543210`, and click `Dispatch Call`.
