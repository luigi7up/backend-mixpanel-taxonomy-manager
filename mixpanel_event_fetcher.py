#!/usr/bin/env python3
"""
Mixpanel Event Fetcher
Fetches events from X days before now until now using the Mixpanel Query API.
"""

import requests
import json
import argparse
from datetime import datetime, timedelta
from typing import Dict, List, Any
from dotenv import load_dotenv
import os

def get_mixpanel_events(project_id: str, days_back: int, username: str, password: str) -> List[Dict[str, Any]]:
    """
    Fetch events from Mixpanel using the Query API
    
    Args:
        project_id: Mixpanel project ID
        days_back: Number of days to look back from now
        username: Service account username
        password: Service account password
    
    Returns:
        List of dictionaries containing event names and their counts
    """
    
    # Calculate date range
    end_date = datetime.now()
    start_date = end_date - timedelta(days=days_back)
    
    # Format dates as YYYY-MM-DD
    start_date_str = start_date.strftime('%Y-%m-%d')
    end_date_str = end_date.strftime('%Y-%m-%d')
    
    print(f"📅 Fetching events from {start_date_str} to {end_date_str} ({days_back} days)")
    
    # JQL script to get events and their counts in the date range
    jql_script = f"""
    function main() {{ 
        return Events({{ 
            from_date: "{start_date_str}", 
            to_date: "{end_date_str}" 
        }}).groupBy(["name"], mixpanel.reducer.count()).map(function(g){{ 
            return {{"name": g.key[0], "count": g.value}}; 
        }}); 
    }}
    """
    
    url = f"https://eu.mixpanel.com/api/2.0/jql?project_id={project_id}"
    
    try:
        response = requests.post(
            url,
            auth=(username, password),
            headers={'Content-Type': 'application/json'},
            json={'script': jql_script.strip()},
            timeout=60
        )
        
        response.raise_for_status()
        result = response.json()
        
        if isinstance(result, list):
            print(f"✅ Successfully fetched {len(result)} events")
            return result
        else:
            print(f"❌ Unexpected response format: {type(result)}")
            print(f"Response: {result}")
            return []
            
    except requests.exceptions.RequestException as e:
        print(f"❌ Error calling Mixpanel Query API: {e}")
        return []
    except json.JSONDecodeError as e:
        print(f"❌ Error parsing JSON response: {e}")
        print(f"Response text: {response.text[:500]}")
        return []

def main():
    """Main function to execute the event fetching"""
    # Load environment variables from .env file
    load_dotenv()
    
    # Print usage instructions
    print("🚀 Mixpanel Event Fetcher")
    print("=" * 60)
    print("This script fetches unique event names from Mixpanel for a specified time period.")
    print()
    print("USAGE:")
    print("  python mixpanel_event_fetcher.py                    # Last 24 hours (default)")
    print("  python mixpanel_event_fetcher.py -d 7              # Last 7 days")
    print("  python mixpanel_event_fetcher.py -d 30 -p 12345   # Last 30 days, project 12345")
    print()
    print("PARAMETERS:")
    print("  -d, --days     Number of days to look back from now (default: 1)")
    print("  -p, --project  Mixpanel project ID (default: 3751140)")
    print()
    print("PREREQUISITES:")
    print("  - Mixpanel service account credentials")
    print("  - .env file with MIXPANEL_USERNAME and MIXPANEL_PASSWORD")
    print("=" * 60)
    print()
    
    # Parse command line arguments
    parser = argparse.ArgumentParser(
        description='Fetch events from Mixpanel using the Query API',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python mixpanel_event_fetcher.py                    # Last 24 hours (default)
  python mixpanel_event_fetcher.py -d 7              # Last 7 days
  python mixpanel_event_fetcher.py -d 30 -p 12345   # Last 30 days, project 12345
  python mixpanel_event_fetcher.py --days 1 --project 3751140  # Last 24 hours, project 3751140
        """
    )
    
    parser.add_argument(
        '-d', '--days',
        type=int,
        default=1,
        help='Number of days to look back from now (default: 1)'
    )
    
    parser.add_argument(
        '-p', '--project',
        type=str,
        default='3751140',
        help='Mixpanel project ID (default: 3751140)'
    )
    
    args = parser.parse_args()
    
    # Get credentials from environment variables
    username = os.getenv('MIXPANEL_USERNAME')
    password = os.getenv('MIXPANEL_PASSWORD')
    
    if not username or not password:
        print("❌ MIXPANEL_USERNAME and MIXPANEL_PASSWORD environment variables must be set")
        print("Please create a .env file with these values or export them in your shell")
        return
    
    print("Mixpanel Event Fetcher")
    print("=" * 50)
    print(f"Project ID: {args.project}")
    print(f"Days back: {args.days}")
    print("=" * 50)
    
    # Fetch events
    events = get_mixpanel_events(args.project, args.days, username, password)
    
    if events:
        print(f"\n📊 Events found in the last {args.days} day(s):")
        print("-" * 70)
        print(f"{'#':3s} {'Event Name':<40} {'Count':<10}")
        print("-" * 70)
        
        # Sort events by count (descending) for better readability
        sorted_events = sorted(events, key=lambda x: x['count'], reverse=True)
        total_ingested = sum(event['count'] for event in events)
        
        for i, event in enumerate(sorted_events, 1):
            print(f"{i:3d} {event['name']:<40} {event['count']:<10,}")
        
        print("-" * 70)
        print(f"Total: {len(events)} unique events, {total_ingested:,} total events ingested")
        
        # Add summary explanation
        print("\n" + "=" * 70)
        print("📋 SUMMARY")
        print("=" * 70)
        print(f"In the last {args.days} day(s), there were {len(events)} unique events ingested.")
        print(f"Total events ingested: {total_ingested:,}")
        print("=" * 70)
    else:
        print("❌ No events found or error occurred")
        print("\n" + "=" * 70)
        print("📋 SUMMARY")
        print("=" * 70)
        print(f"In the last {args.days} day(s), there were 0 unique events ingested.")
        print("=" * 70)

if __name__ == "__main__":
    main()
