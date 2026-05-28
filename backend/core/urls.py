from django.urls import path
from .views import (
    LoginView,
    UploadView,
    RecordListView,
    RecordDetailView,
    BatchActionView,
    LockView,
    StatsView,
)

urlpatterns = [
    path("auth/login/", LoginView.as_view(), name="login"),
    path("upload/", UploadView.as_view(), name="upload"),
    path("records/", RecordListView.as_view(), name="record-list"),
    path("records/batch-action/", BatchActionView.as_view(), name="batch-action"),
    path("records/<uuid:pk>/", RecordDetailView.as_view(), name="record-detail"),
    path("records/<uuid:pk>/lock/", LockView.as_view(), name="record-lock"),
    path("stats/", StatsView.as_view(), name="stats"),
]
