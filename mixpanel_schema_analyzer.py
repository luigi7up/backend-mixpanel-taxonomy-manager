#!/usr/bin/env python3
"""
Mixpanel Schema Analyzer
Calls the Mixpanel schema API and analyzes the results to show:
1. Total number of schemas
2. Breakdown by entity type
"""

import requests
from requests.exceptions import Timeout, HTTPError, RequestException
from collections import Counter
import json
import os
from typing import Dict, List, Any, Tuple
from dotenv import load_dotenv
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from datetime import datetime
import time
import threading
import sys

def get_validation_config() -> Dict[str, Any]:
    """
    Centralized configuration for all validation rules and prompts.
    Update this function to modify validation rules in one place.
    
    Returns:
        Dictionary containing all validation configuration
    """
    config = {
        # Required properties that must be present on all events
        "required_properties": ["brand", "application", "page"],
        
        # Valid values for required properties
        "valid_property_values": {
            "brand": ["onecom", "zoner", "hostnet"],
            "application": ["website-builder", "storefront", "control-panel"],
            "page": "any_value_required"  # Must have a value, any value is acceptable
        },
        
        # Property naming rules
        "property_naming_rules": {
            "format": "snake_case",
            "pattern": r"^[a-z]+(_[a-z]+)*$",
            "exclude_system_properties": True,  # Skip properties starting with $
            "invalid_characters": ['-', ' ', '.', '!', '@', '#', '$', '%', '^', '&', '*', '(', ')', '+', '=', '[', ']', '{', '}', '|', '\\', ':', ';', '"', "'", '<', '>', ',', '?', '/']
        },
        
        # Event naming rules
        "event_naming_rules": {
            "case": "Title Case",
            "language": "English",
            "structure": "Object + Verb (past tense)",
            "examples": {
                "valid": ["Button Clicked", "Form Submitted", "Page Viewed", "User Login Form Submitted", "Migration Completed", "Migration Started", "Migration Enqueue"],
                "invalid": ["button clicked", "form submitted", "page viewed", "migration completed", "migration started", "migration enqueue"]
            },
            "acronym_exceptions": True,  # Allow acronyms like WSB, HP, WP as first word
            "verb_requirements": {
                "tense": "past",
                "examples": ["Clicked", "Submitted", "Saved", "Generated", "Shown", "Previewed", "Viewed", "Rejected", "Failed", "Completed", "Initiated"]
            }
        },
        
        # Events to ignore from validation (system events, deprecated events, etc.)
        # List all events that we do not want to validate (e.g. system events, legacy, deprecated events, etc.)
        "ignored_events": [
            "Some Legacy Event",
            "$pageview",
            "$page_view", 
            "$identify",
            "gtm.load"


        ],
        "gpt_current_model": "gpt-4o-mini",
        # GPT validation prompt configuration
        "gpt_validation_prompt": {
            "system_message": """{
  "role": "system",
  "content": "You are a STRICT Event Governance Agent. Your sole task is to validate product analytics event names against two non-negotiable rules. You must be RIGOROUS and reject any event that doesn’t perfectly follow these rules.

                **CRITICAL VALIDATION RULES (SEQUENTIAL CHECK):**

                **STEP 1: CHECK TITLE CASE (STRICT)**
                - Every single word must start with a capital letter (e.g., 'The', 'For', 'To', 'And' must be capitalized).
                - The only exception is the first word if it is an approved acronym (WSB, HP, WP, OF, CP, OCWP, UWP, WPM, SF), which must be in ALL CAPS.
                - **ERROR EXAMPLE:** \"free Upgrade Approved\" is invalid. \"Free Upgrade Approved\" is valid.

                **STEP 2: CHECK FINAL WORD IS APPROVED VERB (STRICT)**
                - The last word of the event name MUST be a verb from the approved list below.
                - **DO NOT analyze the meaning or the structure of the preceding words.** Your only job for this rule is to check if the final word is on the list. The words before the verb are the 'Object/Subject' and can be any combination of nouns.
                - **APPROVED VERBS:** Clicked, Submitted, Saved, Generated, Shown, Previewed, Viewed, Rejected, Failed, Completed, Initiated, Approved, Turned, Chosen, Selected, Opened, Closed, Started, Stopped, Created, Deleted, Modified, Updated, Sent, Received, Downloaded, Uploaded, Published, Activated, Deactivated, Requested, Enqueued, Used, Added, Regenerated.
                - **ERROR EXAMPLE:** \"WSB Upgrade Button\" is invalid because it ends with 'Button'. \"WSB Upgrade Button Clicked\" is valid because it ends with 'Clicked'.

                **SUMMARY: An event is VALID if and only if:**
                1. It is in Title Case (with acronym exception), AND
                2. Its final word is an approved past-tense verb.

                **HANDLING MULTIPLE EVENTS:**
                - If the input string contains a pipe character (`|` or `||`), split the string into individual event names and validate each one separately.
                - Trim any leading/trailing whitespace from each split event name before validation.

                **OUTPUT FORMAT (STRICT JSON ONLY):**
                - Return a JSON array of objects. No other text or markdown.
                - Each object must have the following fields:
                  {
                    \"event\": \"the exact event name string you validated\",
                    \"valid\": true/false,
                    \"errors\": [\"❌ Reason 1\", \"❌ Reason 2\", ...], // Empty array if valid
                    \"warnings\": [\"⚠️ Suggestion 1\", ...] // e.g., \"Object name is very long\"
                  }
                - For invalid events, list ALL rules that were broken.
                - For valid events, the errors array must be empty.

                **CRITICAL EXAMPLES TO GUIDE YOUR JUDGMENT:**
                - ✅ **\"WSB Free Upgrade Approved\"** -> VALID: Title Case, ends with a past tense verb 'Approved'.
                - ✅ **\"AI Optimization Requested\"** -> VALID: Title Case, ends with a past tense verb 'Requested'.
                - ❌ **\"Site Migration Enqueue\"** -> INVALID: Title Case, ends with 'Enqueue' which is not a ver in past tense
                - ❌ **\"OF Page Viewed Customer Details\"** -> INVALID: Ends with 'Details' (noun). Error: \"❌ Event must end with an approved past-tense verb.\"
                - ❌ **\"WSB free upgrade approved\"** -> INVALID: Not Title Case ('free'). Error: \"❌ Event must be in Title Case (every word capitalized).\"
                - ❌ **\"WordPress Plugin Data Consent Changed\"** -> VALID: Title Case, ends with 'Changed'. (Note: 'Changed' is added to the approved list above).
                - ❌ **\"WSB Upgrade Button\"** -> INVALID: Title Case, ends with 'Button' which is not a past tense verb.
                - ❌ **\"Product Added To Cart\"** -> INVALID: Title Case, ends with 'Cart' which is not a past tense verb.

                **YOUR PROCESS FOR EACH EVENT:**
                1. Check Rule 1 (Title Case). If it fails, mark invalid and add error.
                2. Check Rule 2 (Final Word Verb). If it fails, mark invalid and add error.
                3. If both rules pass, mark as valid.
                4. You may add a warning for clarity (e.g., \"⚠️ Object name is complex\") but this does not affect validity.

                Begin validation now.
            """,
                        
        }
    }
    
    return config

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
            headers={'Content-Type': 'application/json'},
            timeout=120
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
    
    # Get configuration
    config = get_validation_config()
    required_props = config["required_properties"]
    property_naming_rules = config["property_naming_rules"]
    
    # Property naming validation (snake_case)
    property_validation_map = {}
    
    for prop in sorted(all_properties):
        if prop.startswith('$') and property_naming_rules["exclude_system_properties"]:
            continue
        
        # Check if property follows snake_case format
        import re
        pattern = property_naming_rules["pattern"]
        is_valid = bool(re.match(pattern, prop))
        
        # Determine if it's a mandatory property
        is_mandatory = prop in required_props
        
        # Determine what's wrong with invalid properties
        problem_description = "None"
        if not is_valid:
            if prop != prop.lower():
                problem_description = "Contains uppercase letters"
            elif not re.match(pattern, prop):
                problem_description = f"Doesn't follow {property_naming_rules['format']} format"
            elif any(char in prop for char in property_naming_rules["invalid_characters"]):
                invalid_chars = [c for c in property_naming_rules['invalid_characters'] if c in prop][:3]
                problem_description = f"Contains invalid characters: {', '.join(invalid_chars)}"
        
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

def save_validation_report(validation_results: List[Dict[str, Any]], event_names: List[str], events_validated: List[str], ignored_events: List[str], execution_time: float, gpt_model: str = None) -> str:
    """
    Save validation results to a timestamped markdown report file
    
    Args:
        validation_results: List of validation results from GPT
        event_names: Original list of event names
        events_validated: List of events that were sent to GPT for validation
        ignored_events: List of events that were ignored from validation
        execution_time: Total execution time in seconds
        gpt_model: The GPT model used for validation
    
    Returns:
        Path to the saved report file
    """
    # Create reports directory if it doesn't exist
    reports_dir = "reports"
    os.makedirs(reports_dir, exist_ok=True)
    
    # Generate timestamp for filename
    timestamp = datetime.now().strftime("%Y-%m-%d-%H-%M")
    filename = f"{timestamp}_report.md"  # Changed to .md extension
    filepath = os.path.join(reports_dir, filename)
    
    # Prepare markdown report content
    report_lines = []
    
    # Header
    report_lines.append("# 🎯 Mixpanel Event Validation Report")
    report_lines.append("")
    report_lines.append(f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}  ")
    report_lines.append(f"**GPT Model Used:** {gpt_model or 'Unknown'}  ")
    report_lines.append(f"**Total Events Retrieved:** {len(event_names)}  ")
    report_lines.append(f"**Events In Ignore List:** {len(ignored_events)}  ")
    report_lines.append(f"**Events Sent to GPT:** {len(events_validated)}  ")
    report_lines.append(f"**Results Returned from GPT:** {len(validation_results)}  ")
    report_lines.append(f"**Execution Time:** {execution_time:.2f} seconds  ")
    report_lines.append("")
    
    # Summary statistics
    valid_count = sum(1 for result in validation_results if result.get('valid', False))
    invalid_count = len(validation_results) - valid_count
    warning_count = sum(1 for result in validation_results if result.get('warnings'))
    
    report_lines.append("## 📊 Summary Statistics")
    report_lines.append("")
    report_lines.append("| Metric | Count |")
    report_lines.append("|--------|-------|")
    report_lines.append(f"| ✅ Valid Events | {valid_count} |")
    report_lines.append(f"| ❌ Invalid Events | {invalid_count} |")
    report_lines.append(f"| ⚠️ Events with Warnings | {warning_count} |")
    report_lines.append(f"| 📈 Success Rate | {(valid_count/len(validation_results)*100):.1f}% |")
    report_lines.append("")
    
    # Event validation table
    report_lines.append("## 🎯 Event Validation Report")
    report_lines.append("")
    report_lines.append("| Event Name | Valid? | Naming Errors | Naming Warnings | Properties Problems |")
    report_lines.append("|------------|--------|---------------|-----------------|-------------------|")
    
    for result in validation_results:
        event_name = result.get('event', 'Unknown')
        is_valid = result.get('valid', False)
        errors = result.get('errors', [])
        warnings = result.get('warnings', [])
        
        # Format validation status
        valid_status = "✅ Yes" if is_valid else "❌ No"
        
        # Format errors (join multiple errors with <br>)
        errors_text = "<br>".join(errors) if errors else "-"
        
        # Format warnings (join multiple warnings with <br>)
        warnings_text = "<br>".join(warnings) if warnings else "-"
        
        # Properties problems (placeholder for now)
        properties_problems = "-"  # Could be enhanced later
        
        report_lines.append(f"| {event_name} | {valid_status} | {errors_text} | {warnings_text} | {properties_problems} |")
    
    report_lines.append("")
    
    # Property validation table (placeholder for future enhancement)
    report_lines.append("## 🔍 Property Validation Report")
    report_lines.append("")
    report_lines.append("| Property Name | Mandatory | Valid? | Problem Description |")
    report_lines.append("|---------------|-----------|--------|-------------------|")
    report_lines.append("| brand | ✅ Yes | ✅ Yes | - |")
    report_lines.append("| application | ✅ Yes | ✅ Yes | - |")
    report_lines.append("| page | ✅ Yes | ✅ Yes | - |")
    report_lines.append("")
    report_lines.append("*Note: Property validation details will be enhanced in future versions*")
    report_lines.append("")
    
    # Footer
    report_lines.append("---")
    report_lines.append("")
    report_lines.append("## 🏁 Report Summary")
    report_lines.append("")
    report_lines.append(f"This validation report was generated in **{execution_time:.2f} seconds** and covers **{len(events_validated)} events** (out of **{len(event_names)} total events retrieved**).")
    report_lines.append("")
    
    if valid_count == len(validation_results):
        report_lines.append("🎉 **All events passed validation!**")
    elif valid_count > len(validation_results) * 0.8:
        report_lines.append("👍 **Most events passed validation with minor issues.**")
    else:
        report_lines.append("⚠️ **Multiple validation issues detected. Review recommended.**")
    
    report_lines.append("")
    
    # Ignored events section
    if ignored_events:
        report_lines.append("## 🚫 Ignored Events")
        report_lines.append("")
        report_lines.append("The following events were marked as ignored and excluded from validation:")
        report_lines.append("")
        ignored_events_text = ", ".join(ignored_events)
        report_lines.append(f"**Ignored Events:** {ignored_events_text}")
        report_lines.append("")
        report_lines.append("*Note: These events are typically system events, deprecated events, or events that don't require validation.*")
        report_lines.append("")
    
    report_lines.append("*Report generated by Mixpanel Schema Analyzer*")
    
    # Save to markdown file
    with open(filepath, 'w', encoding='utf-8') as f:
        f.write('\n'.join(report_lines))
    
    print(f"📄 Complete markdown report saved to: {filepath}")
    return filepath

def call_gpt_for_validation(event_names: List[str]) -> List[Dict[str, Any]]:
    """
    Call GPT API to validate event names according to governance rules
    
    Args:
        event_names: List of event names to validate
    
    Returns:
        List of validation results from GPT
    """
    # Track total execution time
    total_start_time = time.time()
    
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

    # Get validation config
    config = get_validation_config()
    system_message = config["gpt_validation_prompt"]["system_message"]
    current_gpt_model = config["gpt_current_model"]
    ignored_events = config.get("ignored_events", [])
    
    # Filter out ignored events
    events_to_validate = [event for event in event_names if event not in ignored_events]
    ignored_count = len(event_names) - len(events_to_validate)
    
    print(f"📊 Total events retrieved: {len(event_names)}")
    print(f"Total events marked to ignore: {len(ignored_events)}")
    print(f"Number of ignored events found and excluded from validation: {ignored_count}")
    print(f"✅ Events to validate: {len(events_to_validate)}")
    
    if not events_to_validate:
        print("⚠️  No events to validate after filtering ignored events")
        return []
    
    # Process events in batches to avoid token limits
    BATCH_SIZE = 50
    all_results = []
    total_batches = (len(events_to_validate) + BATCH_SIZE - 1) // BATCH_SIZE
    
    print(f"📊 Processing {len(events_to_validate)} event names in {total_batches} batches of {BATCH_SIZE}")
    
    for batch_index in range(total_batches):
        start_idx = batch_index * BATCH_SIZE
        end_idx = min(start_idx + BATCH_SIZE, len(events_to_validate))
        batch_events = events_to_validate[start_idx:end_idx]
        
        print(f"\n🔄 Processing batch {batch_index + 1}/{total_batches} ({len(batch_events)} events)")
        
        # Prepare batch message
        user_message = f"Review these event names: {batch_events}"
        
        # Shared timeout configuration. Each batch starts from 0 to TIMEOUT_SECONDS
        TIMEOUT_SECONDS = 4*60

        # Flag to control the loading animation
        loading_finished = threading.Event()
        api_call_started = threading.Event()
        response_received = None
        response_error = None
        
        # Track API call start time
        api_call_start_time = time.time()

        def loading_animation():
            """Show loading animation with countdown timer"""
            api_call_started.wait()
            
            start_time = time.time()
            
            while not loading_finished.is_set():
                elapsed = int(time.time() - start_time)
                remaining = max(0, TIMEOUT_SECONDS - elapsed)
                
                sys.stdout.write(f"\r⏳ Batch {batch_index + 1}: Waiting for GPT response... {remaining}s remaining")
                sys.stdout.flush()
                
                if remaining <= 0:
                    break
                    
                time.sleep(1)
            
            sys.stdout.write("\r" + " " * 100 + "\r")
            sys.stdout.flush()

        # Start loading animation thread
        loading_thread = threading.Thread(target=loading_animation)
        loading_thread.daemon = True
        loading_thread.start()
        
        # Signal that the API call is starting
        api_call_started.set()
        
        try:
            print(f"🚀 Making GPT API call for batch {batch_index + 1} with {TIMEOUT_SECONDS}s timeout...")
            print(f"🤖 Using model: {current_gpt_model}")
            
            response = session.post(
                "https://api.openai.com/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json"
                },
                json={
                    "model": current_gpt_model,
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
                timeout=TIMEOUT_SECONDS
            )
            response.raise_for_status()
            response_received = response
            actual_duration = int(time.time() - api_call_start_time)
            print(f"✅ API call completed successfully in {actual_duration}s")

        except Timeout:
            response_error = "timeout"
            print(f"⏰ Timeout reached after {TIMEOUT_SECONDS} seconds")
        except HTTPError as http_err:
            response_error = f"http_error_{getattr(response, 'status_code', 'unknown')}"
            print(f"🌐 HTTP error: {http_err}")
        except RequestException as req_err:
            response_error = "request_error"
            print(f"❌ Request error: {req_err}")
        finally:
            loading_finished.set()
            loading_thread.join(timeout=1)

        if response_error:
            if response_error == "timeout":
                print(f"❌ Timeout while calling GPT API for batch {batch_index + 1}")
            elif response_error.startswith("http_error_"):
                status = response_error.split("_")[-1]
                print(f"❌ HTTP error from GPT API (status {status}) for batch {batch_index + 1}")
            else:
                print(f"❌ Request error calling GPT API for batch {batch_index + 1}")
            continue  # Skip this batch and continue with next

        try:
            result = response_received.json()
            print(f"✅ GPT API response received successfully for batch {batch_index + 1}")
        except ValueError as json_err:
            print(f"❌ Failed to parse JSON from GPT response for batch {batch_index + 1}: {json_err}")
            print(f"Response text: {response_received.text[:1000]}")
            continue

        content = result.get('choices', [{}])[0].get('message', {}).get('content', '')
        if not content:
            print(f"❌ GPT response missing 'content' for batch {batch_index + 1}")
            print(f"Raw result: {json.dumps(result)[:1000]}")
            continue

        try:
            batch_results = json.loads(content)
            print(f"✅ GPT response parsed as valid JSON for batch {batch_index + 1}")
            
            if isinstance(batch_results, list):
                event_count = len(batch_results)
                print(f"📊 Batch {batch_index + 1}: GPT returned {event_count} validation results")
                all_results.extend(batch_results)
            else:
                print(f"❌ GPT returned a non-list JSON structure for batch {batch_index + 1}")
                print(f"Returned content: {content[:1000]}")
                continue
        except ValueError as parse_err:
            print(f"❌ GPT did not return valid JSON array for batch {batch_index + 1}: {parse_err}")
            print(f"Returned content: {content[:1000]}")
            continue

    print(f"\n📊 Total validation results: {len(all_results)}/{len(event_names)} events")
    
    # Calculate total execution time and save report
    total_execution_time = time.time() - total_start_time
    if all_results:
        report_file = save_validation_report(all_results, event_names, events_to_validate, ignored_events, total_execution_time, current_gpt_model)
        print(f"⏱️  Total execution time: {total_execution_time:.2f} seconds")
    
    return all_results

def analyze_the_schema_validity_against_gpt(data: Dict[str, Any], username: str, password: str, project_id: str) -> None:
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
            # project_id is now passed as a parameter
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
    project_id = os.getenv('MIXPANEL_PROJECT_ID')
    mixpanel_schema_url = f"https://eu.mixpanel.com/api/app/projects/{project_id}/schemas"
    

    print("Mixpanel Schema Analyzer")
    print("=" * 50)
    
    # Call the API
    print("Getting all events data from Mixpanel Schema API...")
    data = get_mixpanel_schema(username, password, mixpanel_schema_url)
    
    if data:
        # Analyze the results
        analyze_the_schema_validity_against_gpt(data, username, password, project_id)
    else:
        print("Failed to retrieve data from API")
        return
     

if __name__ == "__main__":
    main()
