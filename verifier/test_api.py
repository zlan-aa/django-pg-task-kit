# -*- coding: utf-8 -*-
"""Logic verifier for the ticket-management API task kit.

Runs against a real Postgres (docker compose in repo root) and asserts:

  功能回归（两棵树都必须全过，证明修复没有破坏既有行为）:
    T1  create ticket -> 201 + status event + submitter counter
    T2  list pagination (count / page size / page 3)
    T3  filter by status query param
    T4  retrieve detail (submitter_name / event_count fields)
    T5  update status via PATCH
    T6  delete ticket cascades status events

  缺陷专项 1 —— N+1 查询（workspace FAIL / solution PASS）:
    T7  list endpoint query count must be constant, not 1+2N

  缺陷专项 2 —— 缺事务（workspace FAIL / solution PASS）:
    T8  mid-write failure (note overflows DB varchar(50)) must leave NO
        partial data behind
"""
import pytest
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext

from tickets.models import Member, StatusEvent, Ticket

# 分页 10 行时，正确实现（count + page + prefetch）<= 4 条查询；
# 1+2N 模式在 20 张工单下为 22 条。阈值取 8，只放行常数级实现。
LIST_QUERY_THRESHOLD = 8


@pytest.fixture
def client():
    return Client()


@pytest.fixture
def member():
    return Member.objects.create(name='Alice Demo', email='alice.demo@example.com')


def payload(member_id, title='demo ticket', note='initial note', **kw):
    body = {
        'title': title,
        'description': 'demo description',
        'submitter': member_id,
        'note': note,
    }
    body.update(kw)
    return body


# ---------- 功能回归 ----------

def test_t1_create_ticket_writes_event_and_counter(client, member):
    resp = client.post('/api/tickets/', payload(member.id), content_type='application/json')
    assert resp.status_code == 201, resp.content
    data = resp.json()
    assert data['submitter_name'] == 'Alice Demo'
    assert data['event_count'] == 1
    ticket = Ticket.objects.get(id=data['id'])
    assert ticket.status == 'open'
    assert ticket.status_events.filter(to_status='open').count() == 1
    member.refresh_from_db()
    assert member.ticket_count == 1


def test_t2_list_pagination(client, member):
    for i in range(25):
        Ticket.objects.create(title='t{:02d}'.format(i), submitter=member)
    resp = client.get('/api/tickets/')
    assert resp.status_code == 200
    data = resp.json()
    assert data['count'] == 25
    assert len(data['results']) == 10
    expected_keys = {'id', 'title', 'description', 'status', 'priority',
                     'submitter', 'submitter_name', 'event_count',
                     'created_at', 'updated_at'}
    assert expected_keys <= set(data['results'][0].keys())
    resp3 = client.get('/api/tickets/?page=3')
    assert resp3.status_code == 200
    assert len(resp3.json()['results']) == 5


def test_t3_filter_by_status(client, member):
    Ticket.objects.create(title='ticket-open', submitter=member, status='open')
    Ticket.objects.create(title='ticket-done', submitter=member, status='done')
    resp = client.get('/api/tickets/?status=done')
    assert resp.status_code == 200
    data = resp.json()
    assert data['count'] == 1
    assert data['results'][0]['title'] == 'ticket-done'


def test_t4_retrieve_detail(client, member):
    ticket = Ticket.objects.create(title='detail ticket', submitter=member)
    StatusEvent.objects.create(ticket=ticket, to_status='open', note='n1')
    resp = client.get('/api/tickets/{}/'.format(ticket.id))
    assert resp.status_code == 200
    data = resp.json()
    assert data['title'] == 'detail ticket'
    assert data['submitter_name'] == 'Alice Demo'
    assert data['event_count'] == 1


def test_t5_update_status(client, member):
    ticket = Ticket.objects.create(title='patch me', submitter=member)
    resp = client.patch('/api/tickets/{}/'.format(ticket.id),
                        data={'status': 'in_progress'}, content_type='application/json')
    assert resp.status_code == 200
    ticket.refresh_from_db()
    assert ticket.status == 'in_progress'


def test_t6_delete_ticket_cascades(client, member):
    ticket = Ticket.objects.create(title='delete me', submitter=member)
    StatusEvent.objects.create(ticket=ticket, to_status='open')
    resp = client.delete('/api/tickets/{}/'.format(ticket.id))
    assert resp.status_code == 204
    assert not Ticket.objects.filter(id=ticket.id).exists()
    assert StatusEvent.objects.count() == 0


# ---------- 缺陷专项 1：N+1 查询 ----------

def test_t7_ticket_list_query_count_is_constant(client, member):
    """20 张工单、分页 10 行：查询数必须为常数级，而非 1 + 2N。"""
    for i in range(20):
        ticket = Ticket.objects.create(title='n{:02d}'.format(i), submitter=member)
        StatusEvent.objects.create(ticket=ticket, to_status='open')

    with CaptureQueriesContext(connection) as ctx:
        resp = client.get('/api/tickets/')

    assert resp.status_code == 200
    data = resp.json()
    # 修复不得改变响应内容
    assert data['count'] == 20
    assert len(data['results']) == 10
    assert data['results'][0]['submitter_name'] == 'Alice Demo'
    assert data['results'][0]['event_count'] == 1

    n_queries = len(ctx.captured_queries)
    assert n_queries <= LIST_QUERY_THRESHOLD, (
        'list endpoint issued {} queries for 10 serialized rows '
        '(threshold {}): N+1 defect present'.format(n_queries, LIST_QUERY_THRESHOLD)
    )


# ---------- 缺陷专项 2：缺事务 ----------

def test_t8_no_partial_writes_when_midwrite_fails(client, member):
    """note 超出 DB varchar(50)：三张表写入必须整体回滚，零脏数据。"""
    member.ticket_count = 0
    member.save()
    events_before = StatusEvent.objects.count()
    tickets_before = Ticket.objects.count()

    try:
        resp = client.post(
            '/api/tickets/',
            payload(member.id, title='dirty-ticket', note='x' * 200),
            content_type='application/json',
        )
        status_code = resp.status_code
    except Exception:
        status_code = 500  # test client re-raises unhandled view exceptions

    assert status_code >= 400
    assert not Ticket.objects.filter(title='dirty-ticket').exists(), (
        'mid-write failure left a dirty ticket row: '
        'writes are not wrapped in transaction.atomic'
    )
    assert Ticket.objects.count() == tickets_before
    assert StatusEvent.objects.count() == events_before
    member.refresh_from_db()
    assert member.ticket_count == 0
