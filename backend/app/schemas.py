from pydantic import BaseModel, Field, ConfigDict, field_validator
from typing import Literal
class Input(BaseModel): model_config=ConfigDict(extra='forbid',str_strip_whitespace=True)
class Credentials(Input):
    model_config=ConfigDict(extra='forbid',str_strip_whitespace=False)
    @field_validator('username',mode='before')
    @classmethod
    def normalize_username(cls,value):return value.strip() if isinstance(value,str) else value
    username: str=Field(min_length=3,max_length=160,pattern=r'^[a-zA-Z0-9_@.\-]+$')
    password: str=Field(min_length=10,max_length=128)
class PasswordChange(Input):
    model_config=ConfigDict(extra='forbid',str_strip_whitespace=False)
    old_password: str=Field(max_length=128)
    new_password: str=Field(min_length=10,max_length=128)
class Reason(Input): reason: str=Field(min_length=2,max_length=300)
class CourseIn(Input):
    code: str=Field(min_length=1,max_length=60)
    title: str=Field(min_length=1,max_length=200)
    description: str=Field(default='',max_length=10000)
    cover: str=Field(default='',max_length=2000,pattern=r'^(|/covers/[a-z0-9-]+\.svg|https://[^\s]+)$')
class CoursePatch(Input):
    title: str|None=Field(default=None,min_length=1,max_length=200)
    description: str|None=Field(default=None,max_length=10000)
    cover: str|None=Field(default=None,max_length=2000,pattern=r'^(|/covers/[a-z0-9-]+\.svg|https://[^\s]+)$')
    status: Literal['draft','published','archived']|None=None
class LessonIn(Input):
    title: str=Field(min_length=1,max_length=200)
    sort_order: int=Field(gt=0)
    asset_id: str|None=None
    duration: int=Field(default=0,ge=0,le=86400)
class LessonPatch(Input):
    title: str|None=Field(default=None,min_length=1,max_length=200)
    sort_order: int|None=Field(default=None,gt=0)
    asset_id: str|None=None
    duration: int|None=Field(default=None,ge=0,le=86400)
    status: Literal['active','archived']|None=None
class ShopIn(Input):
    channel: Literal['taobao','douyin','xiaohongshu','manual']
    external_shop_id: str=Field(min_length=1,max_length=100)
class MappingIn(Input):
    shop_id: str
    external_sku: str=Field(min_length=1,max_length=100)
    course_id: str
class MappingPatch(Input):
    course_id: str|None=None
    status: Literal['active','disabled']|None=None
class ItemIn(Input):
    external_line_id: str=Field(min_length=1,max_length=100)
    sku: str=Field(min_length=1,max_length=100)
    quantity: Literal[1]=1
    amount: int=Field(ge=0,le=1_000_000_000_000,strict=True)
class OrderIn(Input):
    shop_id: str
    external_order_id: str=Field(min_length=1,max_length=120)
    source: Literal['manual','demo']='manual'
    items: list[ItemIn]=Field(min_length=1,max_length=30)
class CodeIn(Input): days: int=Field(default=30,ge=1,le=365)
class RedeemIn(Input): code: str=Field(min_length=10,max_length=160)
class PlayIn(Input): replace_existing: bool=False
class ProgressIn(Input): position_seconds: int=Field(ge=0,le=86400)
class RefundIn(Reason): external_refund_id: str=Field(min_length=1,max_length=150)
class StatusIn(Reason): status: Literal['active','disabled']
class RolesIn(Reason): roles: list[Literal['superadmin','asset_manager','operator','auditor']]
