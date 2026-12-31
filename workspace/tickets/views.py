from django.db.models import F
from rest_framework import generics

from .models import Member, StatusEvent, Ticket
from .serializers import TicketSerializer


class TicketListCreate(generics.ListCreateAPIView):
    serializer_class = TicketSerializer

    def get_queryset(self):
        # 缺陷 1（N+1 查询）：直接取全量，列表序列化时每一行都会
        # 额外触发一次 submitter 查询和一次 status_events 计数查询，
        # SQL 条数 = 2N + 常数，接口耗时随数据量线性劣化。
        qs = Ticket.objects.all()
        status = self.request.query_params.get('status')
        if status:
            qs = qs.filter(status=status)
        return qs

    def perform_create(self, serializer):
        # 缺陷 2（缺事务）：ticket 主表、status_event 流水、提交者计数
        # 三步写入没有包裹在数据库事务里，任何一步失败（例如 note 超出
        # DB varchar(50) 触发 DataError）都会留下半写入的脏数据。
        note = serializer.validated_data.pop('note', '')
        member = serializer.validated_data['submitter']
        ticket = serializer.save()
        StatusEvent.objects.create(
            ticket=ticket,
            from_status='',
            to_status=ticket.status,
            note=note,
        )
        Member.objects.filter(pk=member.pk).update(ticket_count=F('ticket_count') + 1)


class TicketDetail(generics.RetrieveUpdateDestroyAPIView):
    queryset = Ticket.objects.all()
    serializer_class = TicketSerializer
