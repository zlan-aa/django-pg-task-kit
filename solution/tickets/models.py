from django.db import models


class Member(models.Model):
    """提交工单的成员（演示用，替代内置用户体系）。"""

    name = models.CharField(max_length=50)
    email = models.EmailField(unique=True)
    ticket_count = models.IntegerField(default=0, verbose_name='累计提交工单数')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class Ticket(models.Model):
    STATUS_CHOICES = [
        ('open', 'Open'),
        ('in_progress', 'In Progress'),
        ('done', 'Done'),
        ('closed', 'Closed'),
    ]
    PRIORITY_CHOICES = [
        ('low', 'Low'),
        ('normal', 'Normal'),
        ('high', 'High'),
    ]

    title = models.CharField(max_length=100)
    description = models.TextField(blank=True, default='')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='open')
    priority = models.CharField(max_length=10, choices=PRIORITY_CHOICES, default='normal')
    submitter = models.ForeignKey(
        Member, on_delete=models.CASCADE, related_name='tickets', verbose_name='提交人'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-id']

    def __str__(self):
        return self.title


class StatusEvent(models.Model):
    """工单状态变更流水：每次状态流转记录一条。"""

    ticket = models.ForeignKey(
        Ticket, on_delete=models.CASCADE, related_name='status_events'
    )
    from_status = models.CharField(max_length=20, blank=True, default='')
    to_status = models.CharField(max_length=20)
    note = models.CharField(max_length=50, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return '{}: {} -> {}'.format(self.ticket_id, self.from_status, self.to_status)
