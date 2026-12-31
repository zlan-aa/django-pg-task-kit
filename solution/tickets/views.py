from django.db import transaction
from django.db.models import F
from rest_framework import generics

from .models import Member, StatusEvent, Ticket
from .serializers import TicketSerializer


class TicketListCreate(generics.ListCreateAPIView):
    serializer_class = TicketSerializer

    def get_queryset(self):
        # 修复 1：外键用 select_related 一次性 JOIN，反向外键流水用
        # prefetch_related 批量预取，SQL 条数与列表行数解耦（常数级）
        qs = Ticket.objects.select_related('submitter').prefetch_related('status_events')
        status = self.request.query_params.get('status')
        if status:
            qs = qs.filter(status=status)
        return qs

    def perform_create(self, serializer):
        # 修复 2：ticket 主表、status_event 流水、提交者计数三步写入
        # 包裹在同一个数据库事务里，任何一步失败整体回滚，不留脏数据
        note = serializer.validated_data.pop('note', '')
        member = serializer.validated_data['submitter']
        with transaction.atomic():
            ticket = serializer.save()
            StatusEvent.objects.create(
                ticket=ticket,
                from_status='',
                to_status=ticket.status,
                note=note,
            )
            Member.objects.filter(pk=member.pk).update(ticket_count=F('ticket_count') + 1)


class TicketDetail(generics.RetrieveUpdateDestroyAPIView):
    # 详情接口同样做批量预取，保持一致的查询行为
    queryset = Ticket.objects.select_related('submitter').prefetch_related('status_events')
    serializer_class = TicketSerializer
