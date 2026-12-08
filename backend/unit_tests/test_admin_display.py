"""Business-name lookup tests only; SQLite is not an application DB substitute."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session
from app.models import Base, Course, Shop, Order, OrderItem
from app.admin_display import describe_records


def test_names_follow_exact_course_shop_and_order_relationships():
    engine=create_engine('sqlite:///:memory:')
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.add_all([Course(id='course-a',code='A',title='课程甲'),Course(id='course-b',code='B',title='课程乙'),
                    Shop(id='shop-a',channel='taobao',external_shop_id='甲店'),Shop(id='shop-b',channel='douyin',external_shop_id='乙店')])
        db.flush()
        db.add_all([Order(id='order-a',shop_id='shop-a',external_order_id='A001',amount=29,source='demo'),
                    Order(id='order-b',shop_id='shop-b',external_order_id='B001',amount=100,source='manual')])
        db.flush()
        db.add_all([OrderItem(id='item-a',order_id='order-a',course_id='course-a',external_line_id='1',sku='SAME-SKU',amount=29),
                    OrderItem(id='item-b',order_id='order-b',course_id='course-b',external_line_id='1',sku='SAME-SKU',amount=100)])
        db.flush()
        rows=[{'course_id':'course-b','order_item_id':'item-b'},{'course_id':'course-a','order_item_id':'item-a'}]
        describe_records(db,rows)
        assert [(r['course_title'],r['shop_channel'],r['external_order_id']) for r in rows]==[('课程乙','douyin','B001'),('课程甲','taobao','A001')]
        assert db.get(Order,'order-a').source=='demo'
        assert all('private_object_key' not in r and 'password_hash' not in r for r in rows)
        queries=[]
        event.listen(engine,'before_cursor_execute',lambda *args:queries.append(args[2]))
        describe_records(db,rows*100)
        assert len(queries)==4  # Batch the lookups instead of querying per displayed row.
    engine.dispose()


def test_missing_or_empty_references_do_not_borrow_another_records_names():
    engine=create_engine('sqlite:///:memory:')
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        assert describe_records(db,[])==[]
        rows=[{'course_id':'missing','order_item_id':'missing'},{'shop_id':'missing'}]
        assert describe_records(db,rows)==rows
        assert all('course_title' not in r and 'external_order_id' not in r for r in rows)
    engine.dispose()


def test_code_filters_match_effective_expiry_without_reclassifying_redeemed_or_void_codes():
    from datetime import datetime, timedelta, timezone
    from app.models import RedeemCode
    from app.admin_display import code_list_statement
    engine=create_engine('sqlite:///:memory:')
    Base.metadata.create_all(engine)
    at=datetime.now(timezone.utc)
    with Session(engine) as db:
        for name,status,delta in [('live','unused',1),('elapsed','unused',-1),('explicit','expired',-1),('used','redeemed',-1),('cancelled','void',-1)]:
            db.add(RedeemCode(id=name,order_item_id=name,course_id='course',code_hmac=name,status=status,expires_at=at+timedelta(days=delta)))
        db.flush()
        assert {x.id for x in db.scalars(code_list_statement('unused',at))}=={'live'}
        assert {x.id for x in db.scalars(code_list_statement('expired',at))}=={'elapsed','explicit'}
        assert {x.id for x in db.scalars(code_list_statement('redeemed',at))}=={'used'}
        assert len(list(db.scalars(code_list_statement('',at))))==5
    engine.dispose()
