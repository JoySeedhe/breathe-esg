from rest_framework import serializers

from .models import AuditEntry, NormalizedRecord, RawDataSource


class RawDataSourceSerializer(serializers.ModelSerializer):
    """Read-only serializer used in upload responses and the stats endpoint."""

    class Meta:
        model = RawDataSource
        fields = [
            "id", "source_type", "original_filename", "status",
            "uploaded_at", "row_count", "error_count", "parse_errors",
        ]
        read_only_fields = fields


class NormalizedRecordListSerializer(serializers.ModelSerializer):
    """
    Lightweight serializer for the paginated records table.

    Exposes only the fields needed to render a table row. The first
    validation message is surfaced as first_message to avoid sending
    the full list on every page load.
    """

    first_message = serializers.SerializerMethodField()

    class Meta:
        model = NormalizedRecord
        fields = [
            "id", "source_type", "scope", "activity_type", "activity_date",
            "facility_name",
            "original_value", "original_unit",
            "normalized_value", "normalized_unit",
            "validation_status", "first_message",
        ]

    def get_first_message(self, obj):
        """Return the first validation message, or None if there are none."""
        messages = obj.validation_messages
        if isinstance(messages, list) and messages:
            return messages[0]
        return None


class AuditEntrySerializer(serializers.ModelSerializer):
    """Serializer for individual audit trail entries, including the acting username."""

    username = serializers.SerializerMethodField()

    class Meta:
        model = AuditEntry
        fields = [
            "id", "action", "previous_status", "new_status",
            "comment", "timestamp", "username",
        ]

    def get_username(self, obj):
        """Return the username of the acting user, or 'system' for automated actions."""
        return obj.user.username if obj.user else "system"


class NormalizedRecordDetailSerializer(serializers.ModelSerializer):
    """
    Full serializer for the record detail panel.

    Includes all metadata fields and the complete audit trail.
    """

    raw_source_filename = serializers.SerializerMethodField()
    audit_trail = AuditEntrySerializer(source="audit_entries", many=True, read_only=True)

    class Meta:
        model = NormalizedRecord
        fields = [
            "id", "source_type", "scope", "activity_type", "activity_date",
            "facility_name",
            "original_value", "original_unit",
            "normalized_value", "normalized_unit",
            "metadata", "validation_status", "validation_messages",
            "created_at", "updated_at",
            "raw_source_filename", "audit_trail",
        ]

    def get_raw_source_filename(self, obj):
        """Return the original filename of the source upload, or None."""
        return obj.raw_source.original_filename if obj.raw_source else None


class BatchActionSerializer(serializers.Serializer):
    """Validates the payload for bulk approve / reject actions."""

    ids = serializers.ListField(child=serializers.UUIDField(), min_length=1)
    action = serializers.ChoiceField(choices=["approve", "reject"])
    comment = serializers.CharField(required=False, default="", allow_blank=True)
