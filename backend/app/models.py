import uuid
from datetime import datetime, timezone
from sqlalchemy import String, Integer, BigInteger, DateTime, ForeignKey, Text, Boolean, UniqueConstraint, CheckConstraint, Index, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

def now(): return datetime.now(timezone.utc)
def uid(): return str(uuid.uuid4())
class Base(DeclarativeBase): pass
class Row:
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
class User(Row, Base):
    __tablename__='users'
    public_code: Mapped[str] = mapped_column(String(24), unique=True)
    username: Mapped[str] = mapped_column(String(160), unique=True)
    password_hash: Mapped[str] = mapped_column(Text)
    password_mode: Mapped[str] = mapped_column(String(16),default='exact')
    status: Mapped[str] = mapped_column(String(16), default='active')
    __table_args__=(CheckConstraint("status IN ('active','disabled')"),)
class Role(Base):
    __tablename__='roles'
    name: Mapped[str]=mapped_column(String(30),primary_key=True)
class UserRole(Base):
    __tablename__='user_roles'
    user_id: Mapped[str]=mapped_column(ForeignKey('users.id'),primary_key=True)
    role: Mapped[str]=mapped_column(ForeignKey('roles.name'),primary_key=True)
class AuthSession(Row,Base):
    __tablename__='auth_sessions'
    user_id: Mapped[str]=mapped_column(ForeignKey('users.id'),index=True)
    token_hash: Mapped[str]=mapped_column(String(64),unique=True)
    expires_at: Mapped[datetime]=mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime|None]=mapped_column(DateTime(timezone=True))
    last_seen_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),default=now)
class Course(Row,Base):
    __tablename__='courses'
    code: Mapped[str]=mapped_column(String(60),unique=True)
    title: Mapped[str]=mapped_column(String(200))
    description: Mapped[str]=mapped_column(Text,default='')
    cover: Mapped[str]=mapped_column(Text,default='')
    status: Mapped[str]=mapped_column(String(20),default='draft')
    __table_args__=(CheckConstraint("status IN ('draft','published','archived')"),)
class VideoAsset(Row,Base):
    __tablename__='video_assets'
    provider: Mapped[str]=mapped_column(String(30),default='local_private')
    private_object_key: Mapped[str]=mapped_column(Text)
    provider_file_id: Mapped[str|None]=mapped_column(Text)
    sha256: Mapped[str]=mapped_column(String(64))
    size_bytes: Mapped[int]=mapped_column(BigInteger)
    mime: Mapped[str]=mapped_column(String(60))
    state: Mapped[str]=mapped_column(String(20),default='ready')
    uploaded_by: Mapped[str]=mapped_column(ForeignKey('users.id'))
    __table_args__=(CheckConstraint("state IN ('uploaded','ready','failed')"),CheckConstraint('size_bytes > 0'))
class Lesson(Row,Base):
    __tablename__='lessons'
    course_id: Mapped[str]=mapped_column(ForeignKey('courses.id'),index=True)
    title: Mapped[str]=mapped_column(String(200))
    sort_order: Mapped[int]=mapped_column(Integer)
    asset_id: Mapped[str|None]=mapped_column(ForeignKey('video_assets.id'))
    duration: Mapped[int]=mapped_column(Integer,default=0)
    status: Mapped[str]=mapped_column(String(16),default='active')
    __table_args__=(UniqueConstraint('course_id','sort_order'),CheckConstraint('sort_order > 0 AND duration >= 0'),CheckConstraint("status IN ('active','archived')"))
class Shop(Row,Base):
    __tablename__='channel_shops'
    channel: Mapped[str]=mapped_column(String(30))
    external_shop_id: Mapped[str]=mapped_column(String(100))
    mode: Mapped[str]=mapped_column(String(24),default='manual')
    status: Mapped[str]=mapped_column(String(20),default='active')
    __table_args__=(UniqueConstraint('channel','external_shop_id'),CheckConstraint("mode IN ('manual','not_connected')"),CheckConstraint("status IN ('active','disabled')"))
class Mapping(Row,Base):
    __tablename__='product_mappings'
    shop_id: Mapped[str]=mapped_column(ForeignKey('channel_shops.id'))
    external_sku: Mapped[str]=mapped_column(String(100))
    course_id: Mapped[str]=mapped_column(ForeignKey('courses.id'))
    status: Mapped[str]=mapped_column(String(20),default='active')
    __table_args__=(UniqueConstraint('shop_id','external_sku'),CheckConstraint("status IN ('active','disabled')"))
class Order(Row,Base):
    __tablename__='orders'
    shop_id: Mapped[str]=mapped_column(ForeignKey('channel_shops.id'))
    external_order_id: Mapped[str]=mapped_column(String(120))
    source: Mapped[str]=mapped_column(String(16),default='manual')
    status: Mapped[str]=mapped_column(String(24),default='pending')
    amount: Mapped[int]=mapped_column(BigInteger)
    currency: Mapped[str]=mapped_column(String(3),default='CNY')
    verified_by: Mapped[str|None]=mapped_column(ForeignKey('users.id'))
    paid_at: Mapped[datetime|None]=mapped_column(DateTime(timezone=True))
    __table_args__=(UniqueConstraint('shop_id','external_order_id'),CheckConstraint('amount >= 0'),CheckConstraint("source IN ('manual','demo')"),CheckConstraint("status IN ('pending','paid_verified','partially_refunded','refunded','cancelled')"))
class OrderItem(Row,Base):
    __tablename__='order_items'
    order_id: Mapped[str]=mapped_column(ForeignKey('orders.id'),index=True)
    external_line_id: Mapped[str]=mapped_column(String(100))
    sku: Mapped[str]=mapped_column(String(100))
    course_id: Mapped[str]=mapped_column(ForeignKey('courses.id'))
    quantity: Mapped[int]=mapped_column(Integer,default=1)
    amount: Mapped[int]=mapped_column(BigInteger)
    status: Mapped[str]=mapped_column(String(24),default='pending')
    __table_args__=(UniqueConstraint('order_id','external_line_id'),CheckConstraint('quantity = 1'),CheckConstraint('amount >= 0'),CheckConstraint("status IN ('pending','paid_verified','refunded','cancelled')"))
class RedeemCode(Row,Base):
    __tablename__='redeem_codes'
    order_item_id: Mapped[str]=mapped_column(ForeignKey('order_items.id'),index=True)
    course_id: Mapped[str]=mapped_column(ForeignKey('courses.id'))
    code_hmac: Mapped[str]=mapped_column(String(64),unique=True)
    key_version: Mapped[str]=mapped_column(String(16),default='v1')
    status: Mapped[str]=mapped_column(String(16),default='unused')
    expires_at: Mapped[datetime]=mapped_column(DateTime(timezone=True))
    redeemed_by: Mapped[str|None]=mapped_column(ForeignKey('users.id'))
    redeemed_at: Mapped[datetime|None]=mapped_column(DateTime(timezone=True))
    __table_args__=(CheckConstraint("status IN ('unused','redeemed','void','expired')"),Index('uq_live_code_item','order_item_id',unique=True,postgresql_where=text("status IN ('unused','redeemed')")))
class Entitlement(Row,Base):
    __tablename__='entitlements'
    user_id: Mapped[str]=mapped_column(ForeignKey('users.id'),index=True)
    course_id: Mapped[str]=mapped_column(ForeignKey('courses.id'),index=True)
    order_item_id: Mapped[str]=mapped_column(ForeignKey('order_items.id'),unique=True)
    redeem_code_id: Mapped[str]=mapped_column(ForeignKey('redeem_codes.id'),unique=True)
    status: Mapped[str]=mapped_column(String(16),default='active')
    granted_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),default=now)
    expires_at: Mapped[datetime|None]=mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime|None]=mapped_column(DateTime(timezone=True))
    reason: Mapped[str|None]=mapped_column(Text)
    __table_args__=(CheckConstraint("status IN ('active','revoked','expired')"),)
class PlaySession(Row,Base):
    __tablename__='play_sessions'
    user_id: Mapped[str]=mapped_column(ForeignKey('users.id'),index=True)
    auth_session_id: Mapped[str]=mapped_column(ForeignKey('auth_sessions.id'))
    entitlement_id: Mapped[str]=mapped_column(ForeignKey('entitlements.id'))
    lesson_id: Mapped[str]=mapped_column(ForeignKey('lessons.id'))
    token_hash: Mapped[str]=mapped_column(String(64),unique=True)
    status: Mapped[str]=mapped_column(String(16),default='active')
    expires_at: Mapped[datetime]=mapped_column(DateTime(timezone=True))
    last_heartbeat_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),default=now)
    revoked_at: Mapped[datetime|None]=mapped_column(DateTime(timezone=True))
    __table_args__=(CheckConstraint("status IN ('active','expired','revoked')"),)
class Progress(Base):
    __tablename__='learning_progress'
    user_id: Mapped[str]=mapped_column(ForeignKey('users.id'),primary_key=True)
    lesson_id: Mapped[str]=mapped_column(ForeignKey('lessons.id'),primary_key=True)
    position_seconds: Mapped[int]=mapped_column(Integer,default=0)
    completed: Mapped[bool]=mapped_column(Boolean,default=False)
    updated_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),default=now)
    __table_args__=(CheckConstraint('position_seconds >= 0'),)
class Refund(Row,Base):
    __tablename__='refunds'
    order_item_id: Mapped[str]=mapped_column(ForeignKey('order_items.id'),unique=True)
    external_refund_id: Mapped[str]=mapped_column(String(150),unique=True)
    amount: Mapped[int]=mapped_column(BigInteger)
    status: Mapped[str]=mapped_column(String(20),default='confirmed')
    confirmed_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),default=now)
    operator_id: Mapped[str]=mapped_column(ForeignKey('users.id'))
    __table_args__=(CheckConstraint('amount >= 0'),CheckConstraint("status = 'confirmed'"))
class Audit(Row,Base):
    __tablename__='audit_logs'
    actor_id: Mapped[str|None]=mapped_column(ForeignKey('users.id'))
    action: Mapped[str]=mapped_column(String(100),index=True)
    target_type: Mapped[str]=mapped_column(String(60))
    target_id: Mapped[str]=mapped_column(String(100))
    result: Mapped[str]=mapped_column(String(20),default='success')
    reason: Mapped[str]=mapped_column(Text,default='')
    request_id: Mapped[str]=mapped_column(String(36),index=True)
class IntegrationEvent(Row,Base):
    __tablename__='integration_events'
    shop_id: Mapped[str]=mapped_column(ForeignKey('channel_shops.id'))
    external_event_id: Mapped[str]=mapped_column(String(150))
    event_type: Mapped[str]=mapped_column(String(60))
    status: Mapped[str]=mapped_column(String(20))
    received_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),default=now)
    payload_digest: Mapped[str]=mapped_column(String(64))
    __table_args__=(UniqueConstraint('shop_id','external_event_id'),)
class RateBucket(Base):
    __tablename__='rate_buckets'
    key: Mapped[str]=mapped_column(String(64),primary_key=True)
    window: Mapped[int]=mapped_column(BigInteger)
    count: Mapped[int]=mapped_column(Integer,default=0)
