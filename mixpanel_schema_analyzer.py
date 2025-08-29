#!/usr/bin/env python3
"""
Mixpanel Schema Analyzer
Calls the Mixpanel schema API and analyzes the results to show:
1. Total number of schemas
2. Breakdown by entity type
"""

import requests
from collections import Counter
import json
import os
from typing import Dict, List, Any, Tuple
from dotenv import load_dotenv
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from datetime import datetime

def get_mixpanel_schema(username: str, password: str, url: str) -> Dict[str, Any]:
    """
    Call the Mixpanel schema API with basic authentication
    
    Args:
        username: Service account username
        password: Service account secret
        url: API endpoint URL
    
    Returns:
        API response as dictionary
    """
    try:
        response = requests.get(
            url,
            auth=(username, password),
            headers={'Content-Type': 'application/json'}
        )
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        print(f"Error calling API: {e}")
        return {}

def update_single_event_lexicon_description(username: str, password: str, project_id: str, event_name: str, description: str) -> bool:
    """
    Update the description of an event in Mixpanel Schema
    
    Args:
        username: Service account username
        password: Service account secret
        project_id: Mixpanel project ID
        event_name: Name of the event to update
        description: New description for the event
    
    Returns:
        True if successful, False otherwise
    """
    # URL encode the event name for the API endpoint
    import urllib.parse
    encoded_event_name = urllib.parse.quote(event_name, safe='')
    
    url = f"https://eu.mixpanel.com/api/app/projects/{project_id}/schemas/event/{encoded_event_name}"
    
    try:
        response = requests.post(
            url,
            auth=(username, password),
            headers={'Content-Type': 'application/json'},
            json={
                "$schema": "http://json-schema.org/draft-07/schema",
                "description": description
            },
            timeout=30
        )
        
        if response.status_code == 200:
            print(f"✅ Updated Schema for '{event_name}' with description: {description}")
            return True
        else:
            print(f"❌ Failed to update Schema for '{event_name}'. Status: {response.status_code}")
            print(f"Response: {response.text[:500]}")
            return False
            
    except Exception as e:
        print(f"❌ Error updating Schema for '{event_name}': {e}")
        return False

def generate_event_name_report(invalid_events: List[Dict[str, Any]], warning_events: List[Dict[str, Any]], valid_events: List[Dict[str, Any]], results: List[Dict[str, Any]]) -> None:
    """
    Generate comprehensive table report for event validation results
    """
    print("\n🎯 EVENT VALIDATION REPORT")
    print("=" * 120)
    
    # Create a mapping of event names to their validation results
    event_validation_map = {}
    
    # Add invalid events
    for result in invalid_events:
        event_name = result.get('event', 'Unknown')
        event_validation_map[event_name] = {
            'valid': False,
            'naming_errors': result.get('errors', []),
            'naming_warnings': result.get('warnings', []),
            'properties_problems': []
        }
    
    # Add warning events
    for result in warning_events:
        event_name = result.get('event', 'Unknown')
        if event_name not in event_validation_map:
            event_validation_map[event_name] = {
                'valid': False,
                'naming_errors': result.get('errors', []),
                'naming_warnings': result.get('warnings', []),
                'properties_problems': []
            }
        else:
            event_validation_map[event_name]['naming_warnings'].extend(result.get('warnings', []))
    
    # Add valid events
    for result in valid_events:
        event_name = result.get('event', 'Unknown')
        if event_name not in event_validation_map:
            event_validation_map[event_name] = {
                'valid': True,
                'naming_errors': [],
                'naming_warnings': result.get('warnings', []),
                'properties_problems': []
            }
    
    # Now check properties for each event
    required_props = ["brand", "application", "page"]
    valid_brands = ["onecom", "zoner", "hostnet"]
    valid_applications = ["website-builder", "storefront", "control-panel"]
    
    for schema in results:
        event_name = schema.get('name', 'Unknown')
        if event_name in event_validation_map:
            schema_json = schema.get('schemaJson', {})
            properties = schema_json.get('properties', {})
            
            property_issues = []
            
            # Check for missing required properties
            for required_prop in required_props:
                if required_prop not in properties:
                    property_issues.append(f"Missing: {required_prop}")
            
            # Check brand value
            if 'brand' in properties:
                brand_prop = properties['brand']
                if 'examples' in brand_prop and brand_prop['examples']:
                    brand_value = brand_prop['examples'][0] if brand_prop['examples'] else ""
                    if brand_value not in valid_brands:
                        property_issues.append(f"Invalid brand: {brand_value} (must be: {', '.join(valid_brands)})")
                else:
                    property_issues.append("Missing brand value")
            
            # Check application value
            if 'application' in properties:
                app_prop = properties['application']
                if 'examples' in app_prop and app_prop['examples']:
                    app_value = app_prop['examples'][0] if app_prop['examples'] else ""
                    if app_value not in valid_applications:
                        property_issues.append(f"Invalid application: {app_value} (must be: {', '.join(valid_applications)})")
                else:
                    property_issues.append("Missing application value")
            
            # Check page has value
            if 'page' in properties:
                page_prop = properties['page']
                if 'examples' not in page_prop or not page_prop['examples']:
                    property_issues.append("Missing page value")
            
            event_validation_map[event_name]['properties_problems'] = property_issues
    
    # Print table header
    print(f"{'Event Name':<40} {'Valid?':<8} {'Naming Errors':<25} {'Naming Warnings':<25} {'Properties Problems':<30}")
    print("-" * 120)
    
    # Print all events in table format
    for event_name, validation_data in sorted(event_validation_map.items()):
        valid_status = "✅" if validation_data['valid'] else "❌"
        
        naming_errors = "; ".join(validation_data['naming_errors']) if validation_data['naming_errors'] else "None"
        naming_warnings = "; ".join(validation_data['naming_warnings']) if validation_data['naming_warnings'] else "None"
        properties_problems = "; ".join(validation_data['properties_problems']) if validation_data['properties_problems'] else "None"
        
        # Truncate long text to fit in columns
        naming_errors = naming_errors[:22] + "..." if len(naming_errors) > 25 else naming_errors
        naming_warnings = naming_warnings[:22] + "..." if len(naming_warnings) > 25 else naming_warnings
        properties_problems = properties_problems[:27] + "..." if len(properties_problems) > 30 else properties_problems
        
        print(f"{event_name:<40} {valid_status:<8} {naming_errors:<25} {naming_warnings:<25} {properties_problems:<30}")
    
    print("=" * 120)
    print(f"Total Events: {len(event_validation_map)}")
    print(f"Valid Events: {len([e for e in event_validation_map.values() if e['valid']])}")
    print(f"Invalid Events: {len([e for e in event_validation_map.values() if not e['valid']])}")

def generate_property_validation_report(results: List[Dict[str, Any]], all_properties: set) -> None:
    """
    Generate comprehensive table report for property validation
    """
    print("\n🔍 PROPERTY VALIDATION REPORT")
    print("=" * 80)
    
    # Required properties that must be present on all events
    required_props = ["brand", "application", "page"]
    
    # Property naming validation (snake_case)
    property_validation_map = {}
    
    for prop in sorted(all_properties):
        if prop.startswith('$'):  # Skip system properties
            continue
        
        # Check if property follows snake_case format
        import re
        is_valid = bool(re.match(r'^[a-z]+(_[a-z]+)*$', prop))
        
        # Determine if it's a mandatory property
        is_mandatory = prop in required_props
        
        # Determine what's wrong with invalid properties
        problem_description = "None"
        if not is_valid:
            if prop != prop.lower():
                problem_description = "Contains uppercase letters"
            elif not re.match(r'^[a-z]+(_[a-z]+)*$', prop):
                problem_description = "Doesn't follow snake_case format"
            elif any(char in prop for char in ['-', ' ', '.']):
                problem_description = "Contains invalid characters (hyphens, spaces, dots)"
        
        property_validation_map[prop] = {
            'valid': is_valid,
            'mandatory': is_mandatory,
            'problem': problem_description
        }
    
    # Print table header
    print(f"{'Property Name':<30} {'Mandatory':<12} {'Valid?':<8} {'Problem Description':<30}")
    print("-" * 80)
    
    # Print all properties in table format
    for prop_name, validation_data in sorted(property_validation_map.items()):
        mandatory_mark = "❗" if validation_data['mandatory'] else "  "
        valid_status = "✅" if validation_data['valid'] else "❌"
        problem_desc = validation_data['problem']
        
        # Truncate long problem descriptions
        problem_desc = problem_desc[:27] + "..." if len(problem_desc) > 30 else problem_desc
        
        print(f"{prop_name:<30} {mandatory_mark:<12} {valid_status:<8} {problem_desc:<30}")
    
    print("=" * 80)
    print(f"Total Properties: {len(property_validation_map)}")
    print(f"Valid Properties: {len([p for p in property_validation_map.values() if p['valid']])}")
    print(f"Invalid Properties: {len([p for p in property_validation_map.values() if not p['valid']])}")
    print(f"Mandatory Properties: {len([p for p in property_validation_map.values() if p['mandatory']])}")

# This function has been removed as its functionality is now integrated into generate_event_name_report

def update_invalid_events_in_schema(username: str, password: str, project_id: str, invalid_events: List[Dict[str, Any]]) -> None:
    """
    Update Schema descriptions for all invalid events that have been validated by GPT
    
    Args:
        username: Service account username
        password: Service account secret
        project_id: Mixpanel project ID
        invalid_events: List of events with validation errors
    """

    # For now, we're mocking the functionality of update_invalid_events_in_schema since we need to decide what to do with these events
    print(f"MOCKING THE FUNCTIONALITY OF update_invalid_events_in_schema")
    return

    if not invalid_events:
        print("No invalid events to update in Schema")
        return
    
    print(f"\n🔄 Updating Schema for {len(invalid_events)} invalid events...")
    print("-" * 50)
    
    success_count = 0
    for result in invalid_events:
        event_name = result.get('event', 'Unknown')
        errors = result.get('errors', [])
        
        if errors:
            # Create description with all errors
            error_text = "; ".join(errors)
            current_date = datetime.now().strftime("%d/%m/%Y")
            description = f"[{current_date}] ERRORS: {error_text}"
            
            # Update the Schema
            if update_single_event_lexicon_description(username, password, project_id, event_name, description):
                success_count += 1
    
    print(f"\n📊 Schema Update Summary:")
    print(f"  Successfully updated: {success_count}")
    print(f"  Failed updates: {len(invalid_events) - success_count}")
    print("-" * 50)

def call_gpt_for_validation(event_names: List[str]) -> List[Dict[str, Any]]:
    """
    Call GPT API to validate event names according to governance rules
    
    Args:
        event_names: List of event names to validate
    
    Returns:
        List of validation results from GPT
    """
    api_key = os.getenv('OPENAI_API_KEY')

    

    if api_key:
        print(f"API Key loaded: {api_key[:20]}...")
    else:
        print("❌ OPENAI_API_KEY environment variable not set")
        return []
    

    # Create a resilient session with retries and backoff
    session = requests.Session()
    retries = Retry(total=3, backoff_factor=1.5, status_forcelist=[429, 500, 502, 503, 504], allowed_methods=["POST"]) 
    adapter = HTTPAdapter(max_retries=retries)
    session.mount('https://', adapter)
    session.mount('http://', adapter)

    # Helper to chunk event names to avoid very large prompts
    def chunk_list(items: List[str], chunk_size: int) -> List[List[str]]:
        return [items[i:i + chunk_size] for i in range(0, len(items), chunk_size)]

    all_results: List[Dict[str, Any]] = []
    batches = chunk_list(event_names, 50)

    for batch_index, batch in enumerate(batches, start=1):
        system_message = """You are an Event Governance Agent. Your task is to review a list of product analytics event names and determine for each whether it is valid according to the company naming convention. You must also suggest corrections for invalid names and provide warnings for vague objects or verbs.
                            Rules:
                            1. Language & Case
                            - All event names must be in English.
                            - Use Title Case: every word starts with a capital letter.

                            2. Event Naming Structure
                            - Event names must consist of one or more words describing an object (noun or noun phrase) followed by a verb in past tense (e.g., "Button Clicked", "Form Submitted", "Page Viewed", "User Login Form Submitted").
                            - The verb should describe an action that occurred, such as something being Clicked, Submitted, Saved, Generated, Shown, Previewed, Viewed, Rejected, Failed, Completed, Initiated, etc.
                            - The object part of the event name should clearly communicate which object was affected by the action, e.g., Submit Button Clicked, Upload Image Form Submitted, Page Viewed etc.

                            3. Exceptions
                            - The first word may be an acronym consisting of all capital letters, e.g., WSB Form Submitted, HP Button Clicked, WP Page Viewed.

                            4. Warnings for vague object or verb
                            - Even if an event name is grammatically valid and in Title Case, raise a warning (yellow triangle: ⚠️) if:
                            - The object is too generic (e.g., "Stuff", "Thing", "Item", "Data", "Action")
                            - The verb is too generic to understand what happened clearly
                            - Example warnings:
                            - ⚠️ Object is unclear: which item, form, page, or element does this refer to?
                            - ⚠️ Verb is generic: what exactly was confirmed, updated, or completed?

                            Output Requirements
                            - Return ONLY valid JSON that the app can parse
                            - For each event, include:
                            - `event`: original event name
                            - `valid`: boolean
                            - `errors`: list of strings (prefix each error with ❌)
                            - `warnings`: list of strings (prefix each warning with ⚠️)

                            Example of expected response format:

                            [
                            {
                                "event": "Button Clicked",
                                "valid": true,
                                "errors": [],
                                "warnings": ["⚠️ Object is too generic; unclear which button was clicked"]
                            },
                            {
                                "event": "name of the event",
                                "valid": false,
                                "errors": ["❌ The event name should be in Title Case", "❌ The event name should follow Object + Verb format"],
                                "warnings": []
                            }
                            ]

                            Return ONLY the JSON array, nothing else (no prose, no markdown)."""

        user_message = f"Review these event names: {batch}"
        
        # Print both messages for visibility
        print(f"System message: {system_message[:100]}...")
        print(f"User message: {user_message[:100]}...")


        try:
            response = session.post(
                "https://api.openai.com/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json"
                },
                json={
                    "model": "gpt-4o-mini",
                    "messages": [
                        {
                            "role": "system",
                            "content": system_message
                        },
                        {
                            "role": "user",
                            "content": user_message
                        }
                    ],
                    "temperature": 0.1
                },
                timeout=90
            )
            response.raise_for_status()

            try:
                result = response.json()
                print(f"✅ GPT API response received successfully")
            except ValueError as json_err:
                print(f"❌ Failed to parse JSON from GPT response: {json_err}")
                print(f"Response text: {response.text[:1000]}")
                return []

            content = result.get('choices', [{}])[0].get('message', {}).get('content', '')
            if not content:
                print("❌ GPT response missing 'content'")
                print(f"Raw result: {json.dumps(result)[:1000]}")
                return []

            try:
                batch_results = json.loads(content)
                print(f"✅ GPT response parsed as valid JSON")
                
                if isinstance(batch_results, list):
                    event_count = len(batch_results)
                    print(f"📊 Batch {batch_index}: GPT returned {event_count} events")
                    all_results.extend(batch_results)
                else:
                    print("❌ GPT returned a non-list JSON structure")
                    print(f"Returned content: {content[:1000]}")
                    return []
            except ValueError as parse_err:
                print(f"❌ GPT did not return valid JSON array: {parse_err}")
                print(f"Returned content: {content[:1000]}")
                return []

        except requests.exceptions.Timeout:
            print("❌ Timeout while calling GPT API")
            return []
        except requests.exceptions.HTTPError as http_err:
            status = getattr(response, 'status_code', 'unknown')
            print(f"❌ HTTP error from GPT API (status {status}): {http_err}")
            try:
                print(f"Response: {response.text[:1000]}")
            except Exception:
                pass
            return []
        except requests.exceptions.RequestException as req_err:
            print(f"❌ Request error calling GPT API: {req_err}")
            return []

    print(f"📊 Total events processed by GPT: {len(all_results)}")
    return all_results

def analyze_the_schema_validity_against_gpt(data: Dict[str, Any], username: str, password: str) -> None:
    """
    Analyze the schema data by calling the GPT API, retrieve GPT validation as JSON and then update the schema with the new description that contains errors and warnings
    
    Args:
        data: API response data
        username: Service account username for API calls
        password: Service account password for API calls
    """
    if not data or 'results' not in data:
        print("No data received from API")
        return
    
    results = data['results']
    total_count = len(results)
    
    print(f"Total number of schemas: {total_count}")
    print("-" * 50)
    
    # Count entity types
    entity_type_counts = Counter()
    for schema in results:
        entity_type = schema.get('entityType', 'unknown')
        entity_type_counts[entity_type] += 1
    
    # Print breakdown by entity type
    print("Breakdown by entity type:")
    for entity_type, count in entity_type_counts.most_common():
        print(f"  {entity_type}: {count}")
    
    print("-" * 50)
    
    # Gather all event names into a single array
    event_names = []
    dollar_events = []
    
    for schema in results:
        event_name = schema.get('name', 'Unknown')
        if event_name and event_name.strip():
            if event_name.startswith('$'):
                dollar_events.append(event_name)
            else:
                event_names.append(event_name)
    
    print(f"Gathered {len(event_names)} event names for validation")
    if dollar_events:
        print(f"Filtered out {len(dollar_events)} events starting with $")
        print("Dollar events (not sent to GPT):")
        for event in dollar_events:
            print(f"  ${event[1:]}")  # Remove the $ for display
    
    # Collect all unique property names from schemas for later analysis
    all_properties = set()
    
    for schema in results:
        schema_json = schema.get('schemaJson', {})
        properties = schema_json.get('properties', {})
        
        for property_name in properties.keys():
            all_properties.add(property_name)
    
    # Send event names to GPT for validation
    print("================================================")
    print("Calling GPT: Sending all events for event names Taxonomy validation...")
    validation_results = call_gpt_for_validation(event_names)
    
    if validation_results:
        print("GPT Validation Results:")
        print("-" * 50)
        
        # Categorize events
        invalid_events = []
        warning_events = []
        valid_events = []
        
        for result in validation_results:
            event_name = result.get('event', 'Unknown')
            is_valid = result.get('valid', False)
            errors = result.get('errors', [])
            warnings = result.get('warnings', [])
            
            if not is_valid or errors:
                invalid_events.append(result)
            elif warnings:
                warning_events.append(result)
            else:
                valid_events.append(result)
        
        # Update Schema for invalid events
        if invalid_events:
            # Extract project ID from the URL (assuming it's in the format /projects/{id}/schemas)
            project_id = "3751140"  # Hardcoded for now, could be extracted from URL
            update_invalid_events_in_schema(username, password, project_id, invalid_events)
        
        # Generate comprehensive reports
        generate_reports(invalid_events, warning_events, valid_events, results, all_properties)
    else:
        print("❌ Failed to get validation results from GPT")
    





def generate_reports(invalid_events: List[Dict[str, Any]], warning_events: List[Dict[str, Any]], valid_events: List[Dict[str, Any]], results: List[Dict[str, Any]], all_properties: set) -> None:
    
    # Generate comprehensive reports
    print("\n" + "="*80)
    print("📋 COMPREHENSIVE EVENT GOVERNANCE REPORT")
    print("="*80)


    # Event Name Validation Report
    generate_event_name_report(invalid_events, warning_events, valid_events, results)
    
    # Property Validation Report
    generate_property_validation_report(results, all_properties)

    print("="*80)
    print("📋 END OF REPORT")
    print("="*80)

def main():
    """Main function to execute the schema analysis"""
    # Load environment variables from .env file
    load_dotenv()
    
    # Configuration
    username = os.getenv('MIXPANEL_USERNAME')
    password = os.getenv('MIXPANEL_PASSWORD')
    mixpanel_schema_url = "https://eu.mixpanel.com/api/app/projects/3751140/schemas"
    

    print("Mixpanel Schema Analyzer")
    print("=" * 50)
    
    # Call the API
    print("Getting all events data from Mixpanel Schema API...")
    data = get_mixpanel_schema(username, password, mixpanel_schema_url)
    
    if data:
        # Analyze the results
        analyze_the_schema_validity_against_gpt(data, username, password)
    else:
        print("Failed to retrieve data from API")
        return
     

if __name__ == "__main__":
    main()
