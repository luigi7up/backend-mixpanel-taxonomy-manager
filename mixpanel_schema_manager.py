#!/usr/bin/env python3
"""
Mixpanel Schema Manager

This tool is used to:
1. Download event schemas from Mixpanel Lexicon
2. Generate JSON files for local editing
3. Allow users to modify schemas locally
4. Upload updated schemas back to Mixpanel

Workflow:
- Download: Fetches a specific event's schema and saves it as a JSON file
- Edit: User modifies the JSON file with their preferred editor
- Upload: Reads the modified JSON and updates the schema in Mixpanel

Uses the Mixpanel Lexicon Schemas API for schema management.
"""

import requests
import json
import os
import base64
from typing import Dict, Any, Optional
from dotenv import load_dotenv
from urllib.parse import quote

# Load environment variables
load_dotenv()

class MixpanelSchemaManager:
    def __init__(self, project_id: str, username: str, password: str, region: str = "us"):
        """
        Initialize the Mixpanel Schema Manager
        
        Args:
            project_id: Mixpanel project ID
            username: Service account username
            password: Service account password
            region: Mixpanel region (us or eu)
        """
        self.project_id = project_id
        self.username = username
        self.password = password
        self.region = region
        self.base_url = f"https://{region}.mixpanel.com/api/app/projects/{project_id}/schemas"
        
        # Create session with authentication
        self.session = requests.Session()
        self.session.auth = (username, password)
        self.session.headers.update({
            'Content-Type': 'application/json',
            'Accept': 'application/json'
        })
    
    def download_event_schema(self, event_name: str) -> Optional[Dict[str, Any]]:
        """
        Download schema for a specific event
        
        Args:
            event_name: Name of the event to download schema for
            
        Returns:
            Schema data or None if not found
        """
        try:
            print(f"🔍 Downloading schema for event: {event_name}")
            
            # Get schema for the specific event using the correct endpoint
            encoded_event_name = quote(event_name, safe='')
            response = self.session.get(
                f"{self.base_url}/event/{encoded_event_name}"
            )
            response.raise_for_status()
            
            data = response.json()
            
            # Debug: Print the response structure
            print(f"🔍 API Response structure: {type(data)}")
            print(f"🔍 Full API Response: {json.dumps(data, indent=2)}")
            if isinstance(data, dict):
                print(f"🔍 Response keys: {list(data.keys())}")
                if 'results' in data:
                    print(f"🔍 Results type: {type(data['results'])}")
                    if isinstance(data['results'], dict):
                        print(f"🔍 Results dict keys: {list(data['results'].keys())}")
                        print(f"🔍 Results dict: {data['results']}")
                    elif isinstance(data['results'], list) and data['results']:
                        print(f"🔍 First result type: {type(data['results'][0])}")
                        print(f"🔍 First result: {data['results'][0]}")
            
            if not data or 'results' not in data or not data['results']:
                print(f"❌ No schema found for event: {event_name}")
                return None
            
            # Handle different response structures
            matching_schema = None
            
            if isinstance(data['results'], dict):
                # If results is a dict, it might be the schema itself
                if data['results'].get('name') == event_name:
                    matching_schema = data['results']
                else:
                    # Check if the dict contains the event name as a key
                    if event_name in data['results']:
                        matching_schema = data['results'][event_name]
                    else:
                        # The entire results dict might be the schema
                        matching_schema = data['results']
            elif isinstance(data['results'], list):
                # If results is a list, iterate through it
                for result in data['results']:
                    if isinstance(result, dict):
                        if result.get('name') == event_name:
                            matching_schema = result
                            break
                    elif isinstance(result, str):
                        if result == event_name:
                            matching_schema = {'name': event_name, 'schemaJson': data.get('schemaJson', {})}
                            break
            
            if not matching_schema:
                print(f"❌ No exact match found for event: {event_name}")
                print(f"Available events in response:")
                for result in data['results']:
                    print(f"  - {result.get('name', 'Unknown')}")
                return None
            
            print(f"✅ Schema found for event: {event_name}")
            print(f"📋 Schema contains {len(matching_schema.get('schemaJson', {}).get('properties', {}))} properties")
            
            return matching_schema
            
        except requests.exceptions.RequestException as e:
            print(f"❌ Error downloading schema: {e}")
            return None
    
    
    def save_schema_to_file(self, event_name: str, schema: Dict[str, Any]) -> str:
        """
        Save schema to a JSON file in the schemas-downloads folder
        
        Args:
            event_name: Name of the event
            schema: Schema data to save
            
        Returns:
            Path to the saved file
        """
        # Create schemas-downloads directory if it doesn't exist
        downloads_dir = "schemas-downloads"
        os.makedirs(downloads_dir, exist_ok=True)
        
        # Clean event name for filename
        safe_event_name = "".join(c for c in event_name if c.isalnum() or c in (' ', '-', '_')).rstrip()
        safe_event_name = safe_event_name.replace(' ', '_')
        
        filename = f"{safe_event_name}_schema.json"
        filepath = os.path.join(downloads_dir, filename)
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(schema, f, indent=2, ensure_ascii=False)
        
        print(f"💾 Schema saved to: {filepath}")
        print(f"You can edit the schema in : {filepath} and then upload it using option 2")

        return filepath
    
    def upload_event_schema(self, event_name: str, schema_json: Dict[str, Any]) -> bool:
        """
        Upload/update schema for an event
        
        Args:
            event_name: Name of the event
            schema_json: Schema data to upload
            
        Returns:
            True if successful, False otherwise
        """
        try:
            print(f"📤 Uploading schema for event: {event_name}")
            
            # Prepare the request body
            payload = {
                "entries": [
                    {
                        "entityType": "event",
                        "name": event_name,
                        "schemaJson": schema_json
                    }
                ],
                "truncate": False
            }
            
            response = self.session.post(
                self.base_url,
                json=payload
            )
            response.raise_for_status()
            
            print(f"✅ Schema uploaded successfully for event: {event_name}")
            return True
            
        except requests.exceptions.RequestException as e:
            print(f"❌ Error uploading schema: {e}")
            if hasattr(e, 'response') and e.response is not None:
                try:
                    error_detail = e.response.json()
                    print(f"Error details: {json.dumps(error_detail, indent=2)}")
                except:
                    print(f"Error response: {e.response.text}")
            return False
    
    def list_all_events(self) -> Optional[list]:
        """
        List all events in the project
        
        Returns:
            List of event names or None if error
        """
        try:
            print("📋 Fetching all events...")
            
            response = self.session.get(f"{self.base_url}?entityType=event")
            response.raise_for_status()
            
            data = response.json()
            
            if not data or 'results' not in data:
                print("❌ No events found")
                return None
            
            events = [result['name'] for result in data['results']]
            print(f"✅ Found {len(events)} events")
            
            return events
            
        except requests.exceptions.RequestException as e:
            print(f"❌ Error fetching events: {e}")
            return None

def main():
    """Main function to run the schema manager"""
    
    # Get configuration from environment variables
    project_id = os.getenv('MIXPANEL_PROJECT_ID')
    username = os.getenv('MIXPANEL_USERNAME')
    password = os.getenv('MIXPANEL_PASSWORD')
    region = os.getenv('MIXPANEL_REGION', 'us')
    
    if not all([project_id, username, password]):
        print("❌ Missing required environment variables:")
        print("   MIXPANEL_PROJECT_ID")
        print("   MIXPANEL_USERNAME") 
        print("   MIXPANEL_PASSWORD")
        print("   MIXPANEL_REGION (optional, defaults to 'us')")
        return
    
    # Initialize schema manager
    manager = MixpanelSchemaManager(project_id, username, password, region)
    
    while True:
        print("\n" + "="*60)
        print("🎯 Mixpanel Schema Manager")
        print("="*60)
        print("📥 1. Enter event name, download event schema → Creates JSON file for editing")
        print("📤 2. Upload/update event schema → From edited JSON file")
        print("📋 3. List all events → Show available events in project")
        print("🚪 4. Exit")
        print("\n💡 Workflow: Download → Edit JSON file → Upload")
        
        choice = input("\nSelect an option (1-4): ").strip()
        
        if choice == '1':
            # Download schema
            event_name = input("Enter event name: ").strip()
            if not event_name:
                print("❌ Event name cannot be empty")
                continue
            
            print("💡 Downloading event schema...")
            schema = manager.download_event_schema(event_name)
            if schema:
                manager.save_schema_to_file(event_name, schema)
            else:
                print("❌ Failed to download schema. Please check:")
                print("   - Event name is correct")
                print("   - Event exists in your Mixpanel project")
                print("   - API credentials are valid")
                
        
        elif choice == '2':
            # Upload schema from file
            event_name = input("Enter event name: ").strip()
            if not event_name:
                print("❌ Event name cannot be empty")
                continue
            
            # Check if schema file exists in schemas-downloads folder
            safe_event_name = "".join(c for c in event_name if c.isalnum() or c in (' ', '-', '_')).rstrip()
            safe_event_name = safe_event_name.replace(' ', '_')
            schema_filename = f"{safe_event_name}_schema.json"
            schema_filepath = os.path.join("schemas-downloads", schema_filename)
            
            if not os.path.exists(schema_filepath):
                print(f"❌ Schema file '{schema_filepath}' not found.")
                print("💡 Tip: Use option 1 to download the schema first, then edit the file.")
                continue
            
            print(f"\n📁 Found schema file: {schema_filepath}")
            print("📝 Please make your changes to the JSON file and save it.")
            print("💡 Edit the schema properties, add/remove fields, etc.")
            print("⏳ Press Enter when you're ready to upload the updated schema...")
            
            try:
                input()  # Wait for user to press Enter
                
                # Read the updated JSON file
                with open(schema_filepath, 'r', encoding='utf-8') as f:
                    schema_json = json.load(f)
                
                print(f"📤 Uploading updated schema for '{event_name}'...")
                
                # Upload schema
                success = manager.upload_event_schema(event_name, schema_json)
                if success:
                    print(f"🎉 Schema updated successfully for '{event_name}'")
                    print(f"✅ Changes have been applied to your Mixpanel project")
                else:
                    print(f"❌ Failed to update schema for '{event_name}'")
                
            except FileNotFoundError:
                print(f"❌ Schema file '{schema_filepath}' not found")
            except json.JSONDecodeError as e:
                print(f"❌ Invalid JSON in file: {e}")
                print("💡 Please check your JSON syntax and try again")
            except KeyboardInterrupt:
                print("\n❌ Operation cancelled")
                continue
        
        elif choice == '3':
            # List events
            events = manager.list_all_events()
            if events:
                print(f"\n📋 All events ({len(events)}):")
                for i, event in enumerate(events, 1):
                    print(f"  {i:3d}. {event}")
        
        elif choice == '4':
            print("👋 Goodbye!")
            break
        
        else:
            print("❌ Invalid option. Please select 1-4.")

if __name__ == "__main__":
    main()
