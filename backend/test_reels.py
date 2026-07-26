import time
import requests

API_KEY = 'test-key'
BASE_URL = 'http://127.0.0.1:8000/jobs'

reels = [
    'https://www.instagram.com/reel/DXPYKttjk9O/',
    'https://www.instagram.com/reel/C8q8qU6thbO/', # some random reels
    'https://www.instagram.com/reel/C5s-o-wvk-1/'
]

for url in reels:
    print(f'Testing {url}')
    try:
        resp = requests.post(BASE_URL, json={'url': url}, headers={'X-API-Key': API_KEY})
        resp.raise_for_status()
        job_id = resp.json()['job_id']
        
        while True:
            time.sleep(2)
            status_resp = requests.get(f'{BASE_URL}/{job_id}', headers={'X-API-Key': API_KEY})
            status_data = status_resp.json()
            status = status_data['status']
            if status in ['done', 'failed']:
                print(f'Status: {status}')
                if status == 'failed':
                    print(f'Error: {status_data.get("error_message")}')
                break
            print(f'Polling... current state: {status}')
    except Exception as e:
        print(f'Exception: {e}')
