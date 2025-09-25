# How to run it
`python3 mixpanel_schema_manager.py`

# Mixpanel Schema Manager

A Python tool for managing Mixpanel event schemas through a simple command-line interface. This tool is designed to help you download, edit, and upload event schemas using the Mixpanel Lexicon Schemas API.

## What This Tool Does

This tool is used to:
1. **Download event schemas** from Mixpanel Lexicon
2. **Generate JSON files** for local editing
3. **Allow users to modify schemas** locally with any text editor
4. **Upload updated schemas** back to Mixpanel

## Workflow

The typical workflow is:
- **Download**: Fetches a specific event's schema and saves it as a JSON file
- **Edit**: User modifies the JSON file with their preferred editor (VS Code, vim, etc.)
- **Upload**: Reads the modified JSON and updates the schema in Mixpanel

## Features

- 🔍 **Download Event Schemas**: Get existing schemas for any event and save as JSON
- 📝 **Local Editing**: Edit schemas in your favorite text editor
- 📤 **Upload/Update Schemas**: Upload modified schemas back to Mixpanel
- 📋 **List All Events**: View all events in your project
- 💾 **Automatic File Management**: Handles JSON file creation and naming

## Setup

### 1. Install Dependencies

```bash
pip install requests python-dotenv
```

### 2. Environment Variables

Create a `.env` file with your Mixpanel credentials:

```env
MIXPANEL_PROJECT_ID=your_project_id_here
MIXPANEL_USERNAME=your_service_account_username
MIXPANEL_PASSWORD=your_service_account_password
MIXPANEL_REGION=us
```

### 3. Get Mixpanel Credentials

1. **Project ID**: Found in your Mixpanel project settings
2. **Service Account**: Create a service account in Mixpanel with schema permissions
3. **Region**: Use `us` for US region or `eu` for EU region

## Usage

Run the script:

```bash
python3 mixpanel_schema_manager.py
```

### Menu Options

1. **📥 Download Event Schema** → Creates JSON file for editing
   - Enter the event name
   - Schema will be saved as `schemas-downloads/{event_name}_schema.json`
   - You can then edit this file with any text editor

2. **📤 Upload/Update Event Schema** → From edited JSON file
   - Enter the event name
   - The tool will look for the corresponding JSON file in `schemas-downloads/`
   - Edit the JSON file with your changes
   - Press Enter to upload the updated schema

3. **📋 List All Events** → Show available events in project
   - Displays all events in your Mixpanel project

4. **🚪 Exit**

**💡 Workflow: Download → Edit JSON file → Upload**

## Example Workflow

### Download Existing Schema

```
🎯 Mixpanel Schema Manager
============================================================
1. Download event schema
2. Upload/update event schema
3. List all events
4. Exit

Select an option (1-4): 1
Enter event name: Button Clicked
🔍 Downloading schema for event: Button Clicked
✅ Schema found for event: Button Clicked
💾 Schema saved to: schemas-downloads/Button_Clicked_schema.json
```

### Edit and Upload Schema

```
Select an option (1-4): 2
Enter event name: Button Clicked

📁 Found schema file: schemas-downloads/Button_Clicked_schema.json
📝 Please make your changes to the JSON file and save it.
💡 Edit the schema properties, add/remove fields, etc.
⏳ Press Enter when you're ready to upload the updated schema...

[User edits the JSON file with their preferred editor]

📤 Uploading updated schema for 'Button Clicked'...
✅ Schema uploaded successfully for event: Button Clicked
🎉 Schema updated successfully for 'Button Clicked'
✅ Changes have been applied to your Mixpanel project
```

### Complete Workflow Example

1. **Download**: `schemas-downloads/Button_Clicked_schema.json` is created
2. **Edit**: Open the file in VS Code, add new properties, modify descriptions
3. **Upload**: Run option 2, press Enter when ready, schema is updated in Mixpanel

## API Reference

The script uses the [Mixpanel Lexicon Schemas API](https://developer.mixpanel.com/reference/upload-schemas-for-project):

- **Download**: `GET /api/app/projects/{projectId}/schemas?entityType=event&name={eventName}`
- **Upload**: `POST /api/app/projects/{projectId}/schemas`

## Error Handling

The script handles common errors:
- Missing environment variables
- Invalid JSON input
- Network errors
- API authentication failures
- Event not found

## File Naming

Downloaded schemas are saved in the `schemas-downloads/` folder with safe filenames:
- `Button Clicked` → `schemas-downloads/Button_Clicked_schema.json`
- `WSB Upgrade Approved` → `schemas-downloads/WSB_Upgrade_Approved_schema.json`

## Security

- Credentials are stored in environment variables
- Never commit `.env` files to version control
- Use service accounts with minimal required permissions
