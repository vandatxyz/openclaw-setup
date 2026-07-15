#!/usr/bin/env python3
import json, base64, hmac, hashlib, time, sys
secret_path = '/var/lib/docker/volumes/9router_custom_9router-data/_data/jwt-secret'
with open(secret_path, 'rb') as f:
    secret = f.read().strip()

def b64u(b):
    return base64.urlsafe_b64encode(b).rstrip(b'=').decode('ascii')

now = int(time.time())
h = b64u(json.dumps({'alg': 'HS256', 'typ': 'JWT'}, separators=(',', ':')).encode())
p = b64u(json.dumps({'authenticated': True, 'iat': now, 'exp': now + 86400}, separators=(',', ':')).encode())
s = b64u(hmac.new(secret, f'{h}.{p}'.encode(), hashlib.sha256).digest())
sys.stdout.write(f'auth_token={h}.{p}.{s}')
