import requests
import json
from pathlib import Path

token_file = Path('.token.json')
if not token_file.exists():
    print('No token file found.')
else:
    data = json.loads(token_file.read_text(encoding='utf-8'))
    access_token = data.get('access_token')
    
    url = 'https://graph.facebook.com/v25.0/me/accounts'
    params = {'fields': 'name,instagram_business_account', 'access_token': access_token}
    
    print('Fetching pages and linked Instagram accounts...')
    response = requests.get(url, params=params)
    if response.status_code == 200:
        pages = response.json().get('data', [])
        if not pages:
            print('No Facebook Pages found for this user.')
        else:
            for page in pages:
                print(f"Page Name: {page.get('name')} (ID: {page.get('id')})")
                ig_acct = page.get('instagram_business_account')
                if ig_acct:
                    print(f"  => Linked Instagram Account ID: {ig_acct.get('id')}")
                else:
                    print('  => No linked Instagram account found.')
    else:
        print(f"Error: {response.text}")
