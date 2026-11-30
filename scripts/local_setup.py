"""Create local-only configuration without printing credentials."""
import secrets
from pathlib import Path
root=Path(__file__).resolve().parents[1]
data=root/'data';data.mkdir(exist_ok=True)
p=root/'.env'
if p.exists():
    print('Existing .env preserved')
else:
    p.write_text(f'DATABASE_URL=postgresql+psycopg://postgres@127.0.0.1:55432/postgres\nCODE_HMAC_KEY={secrets.token_hex(32)}\nAPP_ENV=local\nAPP_ORIGIN=http://localhost:5173\nMEDIA_ROOT={data}/private-media\nHW_ADMIN_USERNAME=\nHW_ADMIN_PASSWORD=\nHW_SEED_DEMO=0\n')
    p.chmod(0o600)
    print('Local configuration created; set your own admin credentials in .env')
