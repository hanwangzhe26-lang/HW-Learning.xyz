from app.main import app
from app.core import engine
from sqlalchemy import text
with engine.connect() as c: print('DB tables',c.execute(text("select count(*) from information_schema.tables where table_schema='public'")).scalar())
print('API routes',len(app.routes))
