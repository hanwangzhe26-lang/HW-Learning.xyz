"""Batch business labels for authorized administrative responses only."""
from sqlalchemy import select, or_
from .models import Course, Shop, Order, OrderItem, RedeemCode


def code_list_statement(query, at):
    stmt = select(RedeemCode)
    if query == 'expired':
        return stmt.where(or_(RedeemCode.status == 'expired',
                              (RedeemCode.status == 'unused') & (RedeemCode.expires_at <= at)))
    if query == 'unused':
        return stmt.where(RedeemCode.status == 'unused', RedeemCode.expires_at > at)
    return stmt.where(RedeemCode.status.ilike('%' + query + '%')) if query else stmt


def describe_records(db, rows):
    if not rows:
        return rows
    item_ids = {r['order_item_id'] for r in rows if r.get('order_item_id')}
    items = {x.id: x for x in db.scalars(select(OrderItem).where(OrderItem.id.in_(item_ids)))} if item_ids else {}
    order_ids = {x.order_id for x in items.values()}
    orders = {x.id: x for x in db.scalars(select(Order).where(Order.id.in_(order_ids)))} if order_ids else {}
    course_ids = {r['course_id'] for r in rows if r.get('course_id')}
    courses = {x.id: x for x in db.scalars(select(Course).where(Course.id.in_(course_ids)))} if course_ids else {}
    shop_ids = {r['shop_id'] for r in rows if r.get('shop_id')} | {x.shop_id for x in orders.values()}
    shops = {x.id: x for x in db.scalars(select(Shop).where(Shop.id.in_(shop_ids)))} if shop_ids else {}
    for row in rows:
        if course := courses.get(row.get('course_id')):
            row.update(course_title=course.title, course_code=course.code)
        order = None
        if item := items.get(row.get('order_item_id')):
            row['external_line_id'] = item.external_line_id
            order = orders.get(item.order_id)
            if order:
                row['external_order_id'] = order.external_order_id
        if shop := shops.get(row.get('shop_id') or (order.shop_id if order else None)):
            row.update(shop_channel=shop.channel, external_shop_id=shop.external_shop_id)
    return rows
