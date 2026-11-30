from alembic.config import Config
from alembic import command
command.upgrade(Config('alembic.ini'),'head')
print('Database migrations applied')
