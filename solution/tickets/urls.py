from django.urls import path

from . import views

urlpatterns = [
    path('tickets/', views.TicketListCreate.as_view(), name='ticket-list'),
    path('tickets/<int:pk>/', views.TicketDetail.as_view(), name='ticket-detail'),
]
