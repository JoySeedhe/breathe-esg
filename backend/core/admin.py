from django.contrib import admin
from .models import Client, RawDataSource, NormalizedRecord, AuditEntry


@admin.register(Client)
class ClientAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "created_at")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(RawDataSource)
class RawDataSourceAdmin(admin.ModelAdmin):
    list_display = ("original_filename", "source_type", "status", "client", "uploaded_at", "row_count", "error_count")
    list_filter = ("source_type", "status", "client")
    readonly_fields = ("id", "uploaded_at")


@admin.register(NormalizedRecord)
class NormalizedRecordAdmin(admin.ModelAdmin):
    list_display = (
        "activity_type", "activity_date", "scope", "source_type",
        "original_value", "original_unit", "normalized_value", "normalized_unit",
        "validation_status", "client",
    )
    list_filter = ("validation_status", "scope", "source_type", "client")
    readonly_fields = ("id", "created_at", "updated_at")


@admin.register(AuditEntry)
class AuditEntryAdmin(admin.ModelAdmin):
    list_display = ("action", "previous_status", "new_status", "user", "timestamp", "normalized_record")
    list_filter = ("action",)
    readonly_fields = ("id", "timestamp")
