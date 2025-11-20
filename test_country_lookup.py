#!/usr/bin/env python3
"""
Test script for the get_country_from_ip function
"""

def get_country_from_ip(ip_address):
    """Get country information from IP address using a free geolocation service"""
    if not ip_address:
        return None

    # Handle localhost/local development IPs
    if ip_address in ['127.0.0.1', 'localhost', '::1']:
        return "Local Development"

    try:
        import requests
        # Using ipapi.co for free geolocation (1000 requests/day limit)
        response = requests.get(f'http://ipapi.co/{ip_address}/country_name/', timeout=2)
        if response.status_code == 200:
            country = response.text.strip()
            return country if country and country != 'Undefined' else None
    except Exception as e:
        print(f"Failed to get country for IP {ip_address}: {e}")

    return None

if __name__ == "__main__":
    print('Testing country lookup for different IPs:')
    print(f'127.0.0.1: {get_country_from_ip("127.0.0.1")}')
    print(f'localhost: {get_country_from_ip("localhost")}')
    print(f'::1: {get_country_from_ip("::1")}')
    print(f'None: {get_country_from_ip(None)}')
    print(f'Empty: {get_country_from_ip("")}')
