# OutboundAI — Local Run Guide

## Prerequisites

- Python 3.11
- MongoDB running (local or Atlas URI in `.env`)
- `.env` file filled in (LiveKit, Gemini, Twilio, MongoDB)

---

## 1. Create & activate virtual environment

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

---

## 2. Install dependencies

```powershell
pip install -r requirements.txt
```

---

## 3. Initialize MongoDB (run once)

```powershell
python mongo_init.py
```

---

## 4. Start the FastAPI backend (Terminal 1)

```powershell
uvicorn server:app --host 0.0.0.0 --port 8000 --reload
```

Dashboard UI → http://localhost:8000

---

## 5. Start the LiveKit agent worker (Terminal 2)

```powershell
python agent.py start
```

The worker registers itself as `outbound-caller` with LiveKit Cloud.  
Keep both terminals running — both are required for calls to work.

---

## 6. First-time setup in the dashboard

1. Open http://localhost:8000
2. Go to **Settings** → fill in LiveKit, Gemini, Twilio credentials → Save each group
3. Click **Create SIP Trunk in LiveKit** (under Twilio section)
4. Go to **AI Prompt** → customize for your business → Save
5. Go to **Agents** → create at least one agent profile
6. Go to **Single Call** → enter your number → Dispatch

---

## Verify it's working

Backend health — open http://localhost:8000/api/stats in a browser, should return JSON.

Agent worker — terminal 2 should show:
```
{"message": "registered worker", "agent_name": "outbound-caller", ...}
```

Call flow — after dispatching, terminal 2 logs show:
```
Job started — room: call-...
Dialing +91... via SIP trunk
Call ANSWERED — starting AI session now
Agent session started — AI ready
```
