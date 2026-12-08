"""Administrator writes must be visible through student APIs, without recreating purchases."""
import asyncio
from pathlib import Path
import threading
import pytest
from app import main
from app.models import Lesson
from tests.test_workflow import account, course_setup, order_setup, issue, ok


async def enrolled():
    admin, *_ = await account('superadmin')
    student, *_ = await account()
    course, lesson, asset, shop = await course_setup(admin)
    order, item = await order_setup(admin, shop)
    code = await issue(admin, item)
    await ok(student, 'POST', '/redeem', {'code': code['plaintext']})
    return admin, student, course, lesson, asset


async def replacement(admin):
    raw=(Path(__file__).resolve().parents[2]/'data/demo.mp4').read_bytes()
    response=await admin.call('POST','/admin/assets',files={'file':('replacement.mp4',raw,'video/mp4')})
    assert response.status_code==201,response.text
    return response.json()


@pytest.mark.asyncio
async def test_published_course_edits_and_new_lessons_reach_existing_students():
    admin, student, course, lesson, asset=await enrolled()
    grant=await ok(student,'POST','/lessons/'+lesson['id']+'/play-sessions',{})
    await ok(admin,'PATCH','/admin/courses/'+course['id'],{'title':'更新后的课程名称','description':'新增课程说明'})
    await ok(admin,'PATCH','/admin/lessons/'+lesson['id'],{'title':'更新后的课时名称','sort_order':3,'duration':90})
    new_lesson=await ok(admin,'POST','/admin/courses/'+course['id']+'/lessons',{'title':'新课时','sort_order':2,'duration':60,'asset_id':asset['id']},201)
    public=await ok(student,'GET','/courses/'+course['id'])
    mine=next(c for c in (await ok(student,'GET','/me/courses'))['items'] if c['id']==course['id'])
    for data in (public,mine):
        assert data['title']=='更新后的课程名称' and data['description']=='新增课程说明'
        assert [l['id'] for l in data['lessons']]==[new_lesson['id'],lesson['id']]
        assert data['lessons'][1]['title']=='更新后的课时名称'
        assert data['lessons'][1]['media_revision']==grant['media_revision']
        assert 'asset_id' not in str(data) and 'private_object_key' not in str(data)
    assert (await student.call('POST','/play-sessions/'+grant['session_id']+'/heartbeat')).status_code==200
    assert (await student.call('GET','/courses/'+course['id'])).headers['cache-control']=='no-store'


@pytest.mark.asyncio
async def test_video_replacement_revokes_old_media_but_keeps_the_purchase():
    admin, student, course, lesson, asset=await enrolled()
    grant=await ok(student,'POST','/lessons/'+lesson['id']+'/play-sessions',{})
    new_asset=await replacement(admin)
    assert new_asset['id']!=asset['id']
    await ok(admin,'PATCH','/admin/lessons/'+lesson['id'],{'asset_id':new_asset['id']})
    response=await student.call('GET','/media/'+grant['session_id'],headers={'range':'bytes=0-31'})
    assert response.status_code==403 and response.json()['code']=='PLAY_EXPIRED'
    assert (await student.call('POST','/play-sessions/'+grant['session_id']+'/heartbeat')).status_code==403
    public=await ok(student,'GET','/courses/'+course['id'])
    assert public['lessons'][0]['media_revision']!=grant['media_revision']
    renewed=await ok(student,'POST','/lessons/'+lesson['id']+'/play-sessions',{})
    assert renewed['media_revision']==public['lessons'][0]['media_revision']
    assert (await student.call('GET','/media/'+renewed['session_id'],headers={'range':'bytes=0-31'})).status_code==206
    assert any(c['id']==course['id'] for c in (await ok(student,'GET','/me/courses'))['items'])


@pytest.mark.asyncio
async def test_course_withdrawal_removes_it_from_student_lists_and_detail():
    admin, student, course, lesson, asset=await enrolled()
    await ok(admin,'PATCH','/admin/courses/'+course['id'],{'status':'archived'})
    assert (await student.call('GET','/courses/'+course['id'])).status_code==404
    assert not any(c['id']==course['id'] for c in (await ok(student,'GET','/me/courses'))['items'])
    await ok(admin,'PATCH','/admin/courses/'+course['id'],{'status':'published','title':'恢复发布后的名称'})
    data=next(c for c in (await ok(student,'GET','/me/courses'))['items'] if c['id']==course['id'])
    assert data['title']=='恢复发布后的名称'


@pytest.mark.asyncio
async def test_replacement_cannot_miss_a_play_session_being_created(monkeypatch):
    admin, student, course, lesson, asset=await enrolled()
    new_asset=await replacement(admin)
    held=threading.Event();release=threading.Event();patch_attempted=threading.Event();counter=0
    original_access,original_get=main.lesson_access,main.get
    def observed_get(db,model,identifier,lock=False):
        nonlocal counter
        if model is Lesson and identifier==lesson['id'] and lock:
            counter+=1
            if counter==2:patch_attempted.set()
        return original_get(db,model,identifier,lock)
    def held_access(db,user,identifier):
        value=original_access(db,user,identifier)
        if identifier==lesson['id'] and not held.is_set():
            held.set()
            assert release.wait(2),'test release deadline'
        return value
    with monkeypatch.context() as m:
        m.setattr(main,'get',observed_get);m.setattr(main,'lesson_access',held_access)
        playing=asyncio.create_task(student.call('POST','/lessons/'+lesson['id']+'/play-sessions',{}))
        editing=None
        try:
            assert await asyncio.to_thread(held.wait,1)
            editing=asyncio.create_task(admin.call('PATCH','/admin/lessons/'+lesson['id'],{'asset_id':new_asset['id']}))
            assert await asyncio.to_thread(patch_attempted.wait,1)
        finally:
            release.set()
        grant_response=await playing
        assert grant_response.status_code==200,grant_response.text
        assert editing is not None
        edit_response=await editing
        assert edit_response.status_code==200,edit_response.text
    grant=grant_response.json()
    assert (await student.call('GET','/media/'+grant['session_id'],headers={'range':'bytes=0-31'})).status_code==403
