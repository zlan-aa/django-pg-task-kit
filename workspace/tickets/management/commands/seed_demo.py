import random

from django.core.management.base import BaseCommand
from django.db import transaction

from tickets.models import Member, StatusEvent, Ticket

MEMBER_NAMES = [
    'Alice Zhang', 'Bob Li', 'Carol Wang', 'David Chen',
    'Eve Liu', 'Frank Zhao', 'Grace Xu', 'Henry Sun',
]

TITLE_TOPICS = [
    'login page renders blank on Safari 16',
    'export CSV misses the last row',
    'dashboard chart shows negative latency',
    'password reset email lands in spam',
    'mobile layout overlaps on 320px screens',
    'search index drifts after bulk import',
    'notification badge never clears',
    'API returns 500 on empty filter',
    'pagination jumps back to page 1',
    'attachment preview fails for PDF > 10MB',
    'timezone shown as UTC in activity log',
    'duplicate submit on double click',
]

STATUS_FLOW = ['open', 'in_progress', 'done', 'closed']


class Command(BaseCommand):
    help = 'Seed fictional demo data: 8 members, 200 tickets with status events.'

    def handle(self, *args, **options):
        rng = random.Random(20260101)

        Member.objects.all().delete()
        members = [
            Member.objects.create(name=name, email='{}.example@demo.local'.format(name.split()[0].lower()))
            for name in MEMBER_NAMES
        ]

        created_events = 0
        with transaction.atomic():
            for i in range(200):
                status_idx = rng.randrange(len(STATUS_FLOW))
                ticket = Ticket.objects.create(
                    title='[DEMO-{:03d}] {}'.format(i + 1, rng.choice(TITLE_TOPICS)),
                    description='Fictional demo ticket for local evaluation only.',
                    status=STATUS_FLOW[status_idx],
                    priority=rng.choice(['low', 'normal', 'high']),
                    submitter=rng.choice(members),
                )
                for j, st in enumerate(STATUS_FLOW[: status_idx + 1]):
                    StatusEvent.objects.create(
                        ticket=ticket,
                        from_status='' if j == 0 else STATUS_FLOW[j - 1],
                        to_status=st,
                        note='seed event #{}'.format(j + 1),
                    )
                    created_events += 1

        for m in members:
            m.ticket_count = m.tickets.count()
            m.save(update_fields=['ticket_count'])

        self.stdout.write(self.style.SUCCESS(
            'seeded: {} members, {} tickets, {} status events'.format(
                len(members), Ticket.objects.count(), created_events
            )
        ))
