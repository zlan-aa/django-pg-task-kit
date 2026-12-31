from rest_framework import serializers

from .models import Ticket


class TicketSerializer(serializers.ModelSerializer):
    submitter_name = serializers.CharField(source='submitter.name', read_only=True)
    # 修复 1（配合视图层的 prefetch_related）：反向外键计数改为
    # SerializerMethodField，直接取预取缓存，不再逐行触发 COUNT 查询
    event_count = serializers.SerializerMethodField()
    # 注意：note 仅在序列化层声明，DB 层 varchar(50) 长度约束不在 API 校验范围内
    note = serializers.CharField(
        required=False, allow_blank=True, write_only=True, default='',
        help_text='初始状态流水备注（写入 status_events.note）',
    )

    class Meta:
        model = Ticket
        fields = [
            'id', 'title', 'description', 'status', 'priority',
            'submitter', 'submitter_name', 'event_count',
            'note', 'created_at', 'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_event_count(self, obj):
        return len(obj.status_events.all())
