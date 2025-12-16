# Product Research Studio

Interactive desktop assistant for quickly gathering specs, features, and pricing cues for any product title using the OpenAI Responses API. The interface launches at roughly half of your display resolution, includes an elevated panel design, and animates orbiting patterns while research is running.

## Prerequisites

- Python 3.10 or newer (3.14 tested)
- An OpenAI API key (`OPENAI_API_KEY`)

## Setup

**Incase:**
   ```powershell
   Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
   ```

1. **Create a virtual environment (optional but recommended)**
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\activate
   ```

2. **Install dependencies**
   ```powershell
   pip install -r requirements.txt
   ```

3. **Configure your API key**
   - Copy `env.example` to `.env`.
   - Set `OPENAI_API_KEY=your_openai_key_here`.

## Run the app

```powershell
python main.py
```

When the window opens, enter a precise product name or model, press **Research**, and watch the animated orbitals while the assistant compiles:

- Manufacturer details
- Dimensions and physical traits
- Highlight features and notable versions
- Indicative price ranges
- Suggested sources for deeper reading

Errors and missing fields are surfaced in the status bar so you can fix credentials and retry quickly.

