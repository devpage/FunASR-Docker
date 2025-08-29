#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Simple health check script for Docker container
"""

import sys
import time
try:
    import urllib.request
    import json
except ImportError:
    print("Failed to import required modules")
    sys.exit(1)

def check_health():
    """Check application health"""
    try:
        # Try to access health endpoint
        url = "http://localhost:8000/system/health"
        req = urllib.request.Request(url, headers={'User-Agent': 'HealthCheck/1.0'})
        
        with urllib.request.urlopen(req, timeout=5) as response:
            if response.status == 200:
                data = json.loads(response.read().decode())
                # Check if the response contains expected health data
                if data.get('status') in ['healthy', 'ok']:
                    print("Health check passed")
                    sys.exit(0)
                else:
                    print(f"Health check failed: {data}")
                    sys.exit(1)
            else:
                print(f"Health check failed with status: {response.status}")
                sys.exit(1)
                
    except Exception as e:
        print(f"Health check error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    check_health()