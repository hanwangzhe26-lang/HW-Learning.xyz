import pytest
from tests.test_workflow import account, course_setup, order_setup, issue, ok


@pytest.mark.asyncio
async def test_authorized_lists_resolve_business_names_without_disclosing_secrets():
    admin, *_ = await account('superadmin')
    student, user, *_ = await account()
    course, lesson, asset, shop = await course_setup(admin)
    order, item = await order_setup(admin, shop)
    code = await issue(admin, item)
    await ok(student, 'POST', '/redeem', {'code': code['plaintext']})
    for path in ('product-mappings', 'orders', 'redeem-codes', 'entitlements'):
        response = await ok(admin, 'GET', '/admin/' + path)
        if path == 'orders':
            row = next(x for x in response['items'] if x['id'] == order['id'])
            assert row['items'][0]['course_title'] == course['title']
            assert row['source'] == 'demo'  # Historical provenance is unchanged.
        else:
            row = next(x for x in response['items'] if x.get('course_id') == course['id'])
            assert row['course_title'] == course['title']
        assert row['shop_channel'] == 'taobao'
        assert row['external_shop_id'] == shop['external_shop_id']
        if path in ('redeem-codes', 'entitlements'):
            assert row['external_order_id'] == order['external_order_id']
            assert row['external_line_id'] == '1'
        for secret in ('code_hmac', 'password_hash', 'private_object_key', 'token_hash', 'plaintext'):
            assert secret not in str(response)
        assert (await student.call('GET', '/admin/' + path)).status_code == 403
    rows = (await ok(admin, 'GET', '/admin/users/' + user['id'] + '/entitlements'))['items']
    assert rows[0]['course_title'] == course['title']
