import uuid
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class Client(models.Model):
    """Tenant root. Every other model has a ForeignKey to Client."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=200)
    slug = models.SlugField(unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class UserProfile(models.Model):
    """Links a Django User to a Client, enabling token-based tenant resolution."""

    ROLE_CHOICES = [
        ("analyst", "Analyst"),
        ("admin", "Admin"),
        ("auditor", "Auditor"),
    ]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profile",
    )
    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name="members")
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default="analyst")

    def __str__(self):
        return f"{self.user.username} → {self.client.slug} ({self.role})"


class RawDataSource(models.Model):
    """
    Immutable record of an uploaded file exactly as received.

    The file field is written once and never modified. file_hash (SHA-256)
    enables deduplication and integrity verification. parse_errors stores
    row-level details for rows that could not be normalised.
    """

    SOURCE_TYPE_CHOICES = [
        ("SAP", "SAP Fuel & Procurement"),
        ("UTILITY", "Utility Electricity"),
        ("TRAVEL", "Corporate Travel"),
    ]
    STATUS_CHOICES = [
        ("PENDING", "Pending"),
        ("PROCESSING", "Processing"),
        ("DONE", "Done"),
        ("ERROR", "Error"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name="raw_sources")
    file = models.FileField(upload_to="raw_uploads/%Y/%m/")
    original_filename = models.CharField(max_length=500, blank=True)
    file_hash = models.CharField(max_length=64, blank=True)
    source_type = models.CharField(max_length=10, choices=SOURCE_TYPE_CHOICES)
    status = models.CharField(max_length=12, choices=STATUS_CHOICES, default="PENDING")
    uploaded_at = models.DateTimeField(auto_now_add=True)
    row_count = models.IntegerField(default=0)
    error_count = models.IntegerField(default=0)
    parse_errors = models.JSONField(default=list, blank=True)

    class Meta:
        ordering = ["-uploaded_at"]

    def __str__(self):
        return f"{self.source_type} – {self.original_filename} ({self.status})"


class NormalizedRecord(models.Model):
    """
    Unified normalised record produced from any of the three source types.

    Every parseable row in a RawDataSource becomes one NormalizedRecord.
    The analyst works exclusively on this table. Source-specific fields
    (plant code, meter number, IATA codes, etc.) are stored in metadata.

    Status transitions are enforced in save(). LOCKED records are permanently
    immutable; REJECTED records are permanently excluded from the review queue.
    """

    SCOPE_CHOICES = [(1, "Scope 1"), (2, "Scope 2"), (3, "Scope 3")]

    VALIDATION_STATUS_CHOICES = [
        ("PENDING", "Pending Review"),
        ("WARNING", "Has Warnings"),
        ("ERROR", "Has Errors"),
        ("APPROVED", "Approved"),
        ("REJECTED", "Rejected"),
        ("LOCKED", "Locked for Audit"),
    ]

    STATUS_TRANSITIONS = {
        "PENDING":  {"APPROVED", "REJECTED"},
        "WARNING":  {"APPROVED", "REJECTED"},
        "ERROR":    {"APPROVED", "REJECTED"},
        "APPROVED": {"LOCKED"},
        "REJECTED": set(),
        "LOCKED":   set(),
    }

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name="records")
    raw_source = models.ForeignKey(
        RawDataSource, on_delete=models.CASCADE, null=True, blank=True, related_name="records"
    )

    source_type = models.CharField(max_length=10)
    scope = models.IntegerField(choices=SCOPE_CHOICES)
    activity_type = models.CharField(max_length=100)
    activity_date = models.DateField()
    facility_name = models.CharField(max_length=200, blank=True)

    original_value = models.FloatField()
    original_unit = models.CharField(max_length=30)

    normalized_value = models.FloatField()
    normalized_unit = models.CharField(max_length=30)

    metadata = models.JSONField(default=dict, blank=True)

    validation_status = models.CharField(
        max_length=10, choices=VALIDATION_STATUS_CHOICES, default="PENDING"
    )
    validation_messages = models.JSONField(default=list, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-activity_date", "-created_at"]
        indexes = [
            models.Index(fields=["client", "validation_status"]),
            models.Index(fields=["client", "scope"]),
            models.Index(fields=["client", "source_type"]),
        ]

    def __str__(self):
        return f"{self.activity_type} | {self.activity_date} | {self.validation_status}"

    def save(self, *args, **kwargs):
        """
        Enforce status transition rules before persisting.

        LOCKED records raise ValidationError unconditionally. Any other
        transition not listed in STATUS_TRANSITIONS also raises.
        """
        if self.pk:
            try:
                current = NormalizedRecord.objects.get(pk=self.pk)
            except NormalizedRecord.DoesNotExist:
                current = None

            if current:
                old_status = current.validation_status
                new_status = self.validation_status

                if old_status == "LOCKED":
                    raise ValidationError(
                        "Cannot modify a LOCKED record — it is immutable for audit."
                    )

                if new_status != old_status and new_status not in self.STATUS_TRANSITIONS.get(old_status, set()):
                    allowed = self.STATUS_TRANSITIONS.get(old_status, set()) or {"none (terminal)"}
                    raise ValidationError(
                        f"Invalid status transition: {old_status} → {new_status}. Allowed: {allowed}."
                    )

        super().save(*args, **kwargs)


class AuditEntry(models.Model):
    """
    Immutable, append-only log of every status change on a NormalizedRecord.

    save() prevents updates to existing entries. delete() is unconditionally
    blocked. Entries are created programmatically by views, never by direct
    API call.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    normalized_record = models.ForeignKey(
        NormalizedRecord, on_delete=models.CASCADE, related_name="audit_entries"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    timestamp = models.DateTimeField(auto_now_add=True)
    action = models.CharField(max_length=30)
    previous_status = models.CharField(max_length=10, blank=True)
    new_status = models.CharField(max_length=10)
    comment = models.TextField(blank=True)

    class Meta:
        ordering = ["-timestamp"]
        verbose_name_plural = "audit entries"

    def save(self, *args, **kwargs):
        """Block updates to existing entries to preserve audit integrity."""
        if self.pk and AuditEntry.objects.filter(pk=self.pk).exists():
            raise ValidationError("Audit entries are immutable and cannot be modified.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        """Block deletion unconditionally to preserve audit integrity."""
        raise ValidationError("Audit entries cannot be deleted.")

    def __str__(self):
        return f"{self.action} → {self.new_status} at {self.timestamp}"
