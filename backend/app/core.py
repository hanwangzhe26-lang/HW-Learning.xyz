import os, hashlib, hmac, secrets
from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from .protection import BoundedPasswordHasher
DATABASE_URL=os.environ.get('DATABASE_URL','')
if not DATABASE_URL.startswith('postgresql'): raise RuntimeError('DATABASE_URL must be PostgreSQL')
SECRET=os.environ.get('CODE_HMAC_KEY','')
if len(SECRET)<32 or 'REPLACE' in SECRET: raise RuntimeError('Set a random CODE_HMAC_KEY (>=32 characters)')
from .environment import runtime_configuration
ENV,ORIGIN=runtime_configuration(os.environ)
MEDIA=Path(os.environ.get('MEDIA_ROOT','./data/private-media')).resolve()
MEDIA.mkdir(parents=True,exist_ok=True)
engine=create_engine(DATABASE_URL,pool_pre_ping=True,pool_size=12,max_overflow=12,pool_timeout=1,connect_args={'connect_timeout':3,'options':'-c statement_timeout=3000 -c lock_timeout=1500 -c idle_in_transaction_session_timeout=60000'})
audit_engine=create_engine(DATABASE_URL,pool_pre_ping=True,pool_size=2,max_overflow=0,pool_timeout=.2,connect_args={'connect_timeout':2,'options':'-c statement_timeout=500 -c lock_timeout=200'})
AuditSession=sessionmaker(audit_engine,expire_on_commit=False)
SessionLocal=sessionmaker(engine,expire_on_commit=False)
passwords=BoundedPasswordHasher()
def digest(x): return hashlib.sha256(x.encode()).hexdigest()
def code_hash(x): return hmac.new(SECRET.encode(),x.replace('-','').replace(' ','').upper().encode(),hashlib.sha256).hexdigest()
def csrf_token():
    value=secrets.token_hex(24)
    return value+'.'+hmac.new(SECRET.encode(),value.encode(),hashlib.sha256).hexdigest()
def csrf_valid(value):
    if not isinstance(value,str) or len(value)>200 or not value.isascii(): return False
    try:
        v,s=value.split('.')
        return hmac.compare_digest(s,hmac.new(SECRET.encode(),v.encode(),hashlib.sha256).hexdigest())
    except (ValueError,AttributeError,TypeError): return False
def db_session():
    with SessionLocal() as db:
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
