"""Make an AFQ Pro (English site) account entry.

  python3 scripts/en_user.py <username> [password]

Prints the password (generated if not given) and the JSON entry to add to the Cloudflare secret EN_USERS:
  Cloudflare → Workers → afq-dashboard → Settings → Variables and Secrets → EN_USERS (type: Secret)
  EN_USERS is one JSON object: {"alice": "pbkdf2-sha256$...", "bob": "pbkdf2-sha256$..."}
To remove someone, delete their key and save; their sessions stop working at once.
Never commit EN_USERS or passwords to the repo.
"""
import base64, hashlib, json, os, secrets, string, sys

ITER = 100000   # Cloudflare Workers' PBKDF2 limit is 100,000


def entry(password):
    salt = os.urandom(16)
    h = hashlib.pbkdf2_hmac('sha256', password.encode(), salt, ITER, 32)
    b = lambda x: base64.urlsafe_b64encode(x).decode().rstrip('=')
    return 'pbkdf2-sha256$%d$%s$%s' % (ITER, base64.b64encode(salt).decode(), b(h))


if __name__ == '__main__':
    if len(sys.argv) < 2:
        print(__doc__); sys.exit(1)
    user = sys.argv[1].strip().lower()
    pw = sys.argv[2] if len(sys.argv) > 2 else '-'.join(''.join(secrets.choice(string.ascii_lowercase + string.digits) for _ in range(5)) for _ in range(4))
    print('username:', user)
    print('password:', pw)
    print('EN_USERS entry:', json.dumps({user: entry(pw)}))
