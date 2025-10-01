

# Overview

This repository provides an API backend consumed by our Events Manager frontend. The backend fetches events from Mixpanel Lexicon, validates them against our taxonomy rules (both regex-style checks and LLM validation), and returns all events with their validation status. It started as two standalone scripts (the schema analyzer and the schema manager) and evolved into a deployable FastAPI service so the frontend can request fresh validation results on demand.


# API Service

A FastAPI service exposes the analyzer as an HTTP endpoint for use from your Vue app.

### Run locally

Install requirements
```bash
cd project_folder
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
````

Run the FastAPI

```bash
uvicorn api_service:app --host 0.0.0.0 --port 8000 --reload
```

Ensure `.env` has `MIXPANEL_USERNAME`, `MIXPANEL_PASSWORD`, `MIXPANEL_PROJECT_ID`, and `OPENAI_API_KEY`.

If requests can take 2–3 minutes, consider:
- Running Uvicorn with higher timeouts (client/proxy dependent):
  ```bash
  uvicorn api_service:app --host 0.0.0.0 --port 8000 --reload --timeout-keep-alive 300
  ```
- Configuring your reverse proxy (e.g., Nginx `proxy_read_timeout 300;`) if you front this service.

### Endpoint

- `GET /analyze`
  - Query params:
    - `project_id` (optional): override `MIXPANEL_PROJECT_ID`
    - `include_dollar_events` (optional, default false)
    - `bypass_cache` (optional, default false): if true, skips the response cache and forces fresh computation
    - `cache_ttl_seconds` (optional): override cache TTL for this request (in seconds)
  - Response example:

```json
[
  {
    "event": "Name of the event",
    "status": "valid|warning|invalid",
    "valid": true,
    "naming_issues": ["Not Title Case", "Event should end with approved verb"],
    "naming_warnings": [],
    "properties_issues": {
      "application": "There should be application property on every event",
      "brand": "The brand is not from the allowed list: zoner, hostnet..."
    },
    "description": "Lexicon description...",
    "owner": "team-or-owner"
  }
]
```

Update allowed CORS origins in `api_service.py` for your Vue app domain.

### Response caching

The API caches the JSON returned by `GET /analyze` to reduce repeated OpenAI validation calls.

- Default cache directory: `.cache/api_analyze` (override with env `ANALYZE_CACHE_DIR`)
- Default TTL: `3600` seconds (override with env `ANALYZE_CACHE_TTL_SECONDS`)
- Per-request overrides:
  - `?bypass_cache=true` forces a fresh run
  - `?cache_ttl_seconds=600` sets TTL for this response only

Every response item includes a `cache_timestamp` (epoch seconds) so the client can decide when to bypass the cache.

Examples:

```bash
# Default cached response
curl 'http://localhost:8000/analyze'

# Force bypass
curl 'http://localhost:8000/analyze?bypass_cache=true'

# Set a custom TTL for this response (10 minutes)
curl 'http://localhost:8000/analyze?cache_ttl_seconds=600'
```

## Dependencies

See `requirements.txt` for full list, including FastAPI and Uvicorn to run the API.

---

## Contributing

To modify validation rules or add new features:

1. **Edit `get_validation_config()`** in `mixpanel_schema_analyzer.py` for rule changes
2. **Update the README** when adding new functionality
3. **Test your changes** with both scripts before committing




# Python scripts 

## How to run the scripts
1. **`python3 mixpanel_schema_analyzer.py`** - Analyzes Mixpanel schema data and validates event naming conventions using GPT
2. **`python3 mixpanel_event_fetcher.py`** - Fetches recent ingested events from Mixpanel using the Query API

## Mixpanel Schema Analysis & Event Fetching Tools

This repository contains two Python scripts for working with Mixpanel data:

1. **`mixpanel_schema_analyzer.py`** - Analyzes Mixpanel schema data and validates event naming conventions using GPT
2. **`mixpanel_event_fetcher.py`** - Fetches recent events from Mixpanel using the Query API

## Prerequisites

- Python 3.7+
- Mixpanel service account credentials
- OpenAI API key (for schema analyzer)

## Installation

1. **Clone the repository:**
   ```bash
   git clone <repository-url>
   cd mixpanel-schema-checker
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Set up environment variables:**
   Create a `.env` file in the project root with your credentials:
   ```bash
   # Mixpanel credentials
   MIXPANEL_USERNAME=schema-api-integration-service-account.xxxxxxx.mp-service-account
   MIXPANEL_PASSWORD=L07EX53vUfWxxxxxxAlcATqsZrvx
   
   # OpenAI API key (for schema analyzer)
   OPENAI_API_KEY=sk-your-openai-api-key-here
   ```

## Script 1: Mixpanel Schema Analyzer

### Purpose
The schema analyzer validates Mixpanel event naming conventions and properties using AI-powered validation. It:

- Fetches all schemas from your Mixpanel project
- Validates event names against governance rules using GPT
- Checks existance of mandatory/required properties (brand, application, page)
- Checks the values for the  mandatory/required properties (brand:onecom, zoner... application:websaitebuilder...)
- Validates property naming conventions (snake_case)
- Generates comprehensive reports in table format
- Updates invalid event descriptions in Mixpanel (optional)

### Configuration
All validation rules are centralized in the `get_validation_config()` function:

- **Required Properties**: `["brand", "application", "page"]`
- **Valid Property Values**: 
  - Brand: `["onecom", "zoner", "hostnet"]`
  - Application: `["website-builder", "storefront", "control-panel"]`
  - Page: Any value required
- **Property Naming**: Must follow `snake_case` format
- **Event Naming**: Title Case, Object + Verb (past tense) structure

### Usage
```bash
python3 mixpanel_schema_analyzer.py
/usr/bin/python3 /Users/luka/projects/mixpanel-schema-checker/mixpanel_schema_analyzer.py
```

### Output
The script generates two main reports:

1. **Event Validation Report** - Table showing all events with validation status
2. **Property Validation Report** - Table showing all properties with naming validation

### Features
- ✅ AI-powered event name validation using GPT
- ✅ Comprehensive property validation
- ✅ Table-formatted reports for easy reading
- ✅ Configurable validation rules in one place
- ✅ Automatic schema updates for invalid events (optional)

---

## Script 2: Mixpanel Event Fetcher

### Purpose
The event fetcher retrieves events that occurred within a specified time range using Mixpanel's Query API. It:

- Fetches events from X days ago until now
- Uses JQL (Mixpanel Query Language) for efficient data retrieval
- Returns unique event names that occurred in the time period
- Configurable project ID and date range

### Usage

#### Basic Usage (Last 24 hours)
```bash
python mixpanel_event_fetcher.py
```

#### Custom Date Range
```bash
# Last 7 days
python mixpanel_event_fetcher.py -d 7

# Last 30 days
python mixpanel_event_fetcher.py -d 30

# Last 1 day (explicit)
python mixpanel_event_fetcher.py -d 1
```

#### Custom Project ID
```bash
# Different project with custom days
python mixpanel_event_fetcher.py -d 7 -p 12345

# Full argument names
python mixpanel_event_fetcher.py --days 7 --project 12345
```

### Command Line Arguments
- `-d, --days`: Number of days to look back (default: 1)
- `-p, --project`: Mixpanel project ID (default: 3751140)

### Output
- 📅 Date range being queried
- 📊 List of unique events found
- ✅ Total count of events
- ❌ Error messages if something goes wrong

---

## Configuration

### Environment Variables
Both scripts require these environment variables in your `.env` file:

```bash
# Required for both scripts
MIXPANEL_USERNAME=your-service-account-username
MIXPANEL_PASSWORD=your-service-account-password

# Required for schema analyzer only
OPENAI_API_KEY=your-openai-api-key
```

### Mixpanel Setup
1. **Create a service account** in your Mixpanel organization
2. **Grant appropriate permissions** (read schemas, read events)
3. **Use the credentials** in your `.env` file

### OpenAI Setup
1. **Get an API key** from [OpenAI Platform](https://platform.openai.com/)
2. **Add it to your `.env` file** as `OPENAI_API_KEY`

---

## Examples

### Schema Analysis
```bash
# Run full schema analysis
python mixpanel_schema_analyzer.py

# Output will show:
# - Total schemas found
# - Entity type breakdown
# - Event validation results
# - Property validation results
```

### Event Fetching
```bash
# Get events from last 24 hours
python mixpanel_event_fetcher.py

# Get events from last week
python mixpanel_event_fetcher.py -d 7

# Get events from last month, different project
python mixpanel_event_fetcher.py -d 30 -p 98765
```

---

## Troubleshooting

### Common Issues

1. **"OPENAI_API_KEY environment variable not set"**
   - Check your `.env` file has the correct variable name
   - Ensure the file is in the project root directory

2. **"MIXPANEL_USERNAME and MIXPANEL_PASSWORD environment variables must be set"**
   - Verify your `.env` file exists and has the right credentials
   - Check the variable names match exactly

3. **"Error calling Mixpanel API"**
   - Verify your service account has the right permissions
   - Check your project ID is correct
   - Ensure your credentials are valid

4. **"Timeout while calling GPT API"**
   - The script uses a 120-second timeout for large requests
   - Check your internet connection
   - Verify your OpenAI API key is valid

### Debug Mode
Both scripts include detailed logging to help troubleshoot issues:
- API response status codes
- Response content previews
- Error details and stack traces

---


## License

This project is for internal use. Please ensure you have appropriate permissions to use Mixpanel and OpenAI APIs.
