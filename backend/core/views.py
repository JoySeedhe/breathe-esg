import hashlib

from django.contrib.auth import authenticate
from django.db.models import Count, Q
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import AuditEntry, NormalizedRecord, RawDataSource
from .parsers.sap_parser import parse_sap_csv
from .parsers.travel_parser import parse_travel_json
from .parsers.utility_parser import parse_utility_csv
from .serializers import (
    BatchActionSerializer,
    NormalizedRecordDetailSerializer,
    NormalizedRecordListSerializer,
    RawDataSourceSerializer,
)


class LoginView(APIView):
    """
    Authenticate a user and return an auth token with client context.

    POST /api/auth/login/
    Body: { username, password }
    Returns: { token, client_slug, client_name, username, role }
    """

    authentication_classes = []
    permission_classes = []

    def post(self, request):
        username = request.data.get("username", "").strip()
        password = request.data.get("password", "")

        if not username or not password:
            return Response(
                {"error": "username and password are required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        user = authenticate(username=username, password=password)
        if not user:
            return Response(
                {"error": "Invalid credentials."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        try:
            profile = user.profile
        except Exception:
            return Response(
                {"error": "No client profile found for this user. Contact your admin."},
                status=status.HTTP_403_FORBIDDEN,
            )

        token, _ = Token.objects.get_or_create(user=user)
        return Response({
            "token": token.key,
            "client_slug": profile.client.slug,
            "client_name": profile.client.name,
            "username": user.username,
            "role": profile.role,
        })


class UploadView(APIView):
    """
    Accept a file upload, compute its SHA-256 hash, and dispatch to the
    appropriate parser based on source_type.

    POST /api/upload/
    Multipart form fields: file, source_type (SAP | UTILITY | TRAVEL)
    Returns the created RawDataSource with row_count and error_count.
    """

    def post(self, request):
        client = request.client
        uploaded_file = request.FILES.get("file")
        source_type = request.data.get("source_type", "").upper()

        if not uploaded_file:
            return Response({"error": "No file provided."}, status=status.HTTP_400_BAD_REQUEST)

        if source_type not in ("SAP", "UTILITY", "TRAVEL"):
            return Response(
                {"error": f"Invalid source_type '{source_type}'. Must be SAP, UTILITY, or TRAVEL."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        raw_source = RawDataSource.objects.create(
            client=client,
            file=uploaded_file,
            original_filename=uploaded_file.name,
            source_type=source_type,
            status="PROCESSING",
        )

        uploaded_file.seek(0)
        raw_bytes = uploaded_file.read()

        raw_source.file_hash = hashlib.sha256(raw_bytes).hexdigest()
        raw_source.save(update_fields=["file_hash"])

        try:
            file_content = raw_bytes.decode("utf-8")
        except UnicodeDecodeError:
            file_content = raw_bytes.decode("latin-1")

        parser_map = {
            "SAP":     parse_sap_csv,
            "UTILITY": parse_utility_csv,
            "TRAVEL":  parse_travel_json,
        }
        parser_map[source_type](file_content, raw_source, client)

        return Response(RawDataSourceSerializer(raw_source).data, status=status.HTTP_201_CREATED)


class RecordListView(APIView):
    """
    Return a paginated, filterable list of NormalizedRecords for the active client.

    GET /api/records/
    Query params: status, scope, source_type, search, date_from, date_to
    """

    def get(self, request):
        client = request.client
        queryset = NormalizedRecord.objects.filter(client=client)

        filter_status = request.query_params.get("status")
        if filter_status:
            queryset = queryset.filter(validation_status=filter_status.upper())

        filter_scope = request.query_params.get("scope")
        if filter_scope:
            try:
                queryset = queryset.filter(scope=int(filter_scope))
            except ValueError:
                pass

        filter_source = request.query_params.get("source_type")
        if filter_source:
            queryset = queryset.filter(source_type=filter_source.upper())

        search_term = request.query_params.get("search")
        if search_term:
            queryset = queryset.filter(
                Q(activity_type__icontains=search_term)
                | Q(facility_name__icontains=search_term)
                | Q(metadata__icontains=search_term)
            )

        date_from = request.query_params.get("date_from")
        date_to = request.query_params.get("date_to")
        if date_from:
            queryset = queryset.filter(activity_date__gte=date_from)
        if date_to:
            queryset = queryset.filter(activity_date__lte=date_to)

        paginator = PageNumberPagination()
        page = paginator.paginate_queryset(queryset, request)
        serializer = NormalizedRecordListSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)


class RecordDetailView(APIView):
    """
    Return full detail for a single NormalizedRecord including metadata and audit trail.

    GET /api/records/<uuid:pk>/
    """

    def get(self, request, pk):
        client = request.client
        try:
            record = NormalizedRecord.objects.get(pk=pk, client=client)
        except NormalizedRecord.DoesNotExist:
            return Response({"error": "Record not found."}, status=status.HTTP_404_NOT_FOUND)

        return Response(NormalizedRecordDetailSerializer(record).data)


class BatchActionView(APIView):
    """
    Apply approve or reject to a batch of NormalizedRecords in a single request.

    POST /api/records/batch-action/
    Body: { ids: [uuid, ...], action: "approve" | "reject", comment: "..." }
    Returns: { updated, skipped, errors }
    """

    def post(self, request):
        client = request.client
        serializer = BatchActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        record_ids = serializer.validated_data["ids"]
        action = serializer.validated_data["action"]
        comment = serializer.validated_data.get("comment", "")

        records = NormalizedRecord.objects.filter(pk__in=record_ids, client=client)
        result = {"updated": 0, "skipped": 0, "errors": []}

        for record in records:
            previous_status = record.validation_status
            reviewable_statuses = ("PENDING", "WARNING", "ERROR")

            if action == "approve" and previous_status in reviewable_statuses:
                record.validation_status = "APPROVED"
                record.save()
                AuditEntry.objects.create(
                    normalized_record=record,
                    user=request.user if request.user.is_authenticated else None,
                    action="APPROVED",
                    previous_status=previous_status,
                    new_status="APPROVED",
                    comment=comment,
                )
                result["updated"] += 1

            elif action == "reject" and previous_status in reviewable_statuses:
                record.validation_status = "REJECTED"
                record.save()
                AuditEntry.objects.create(
                    normalized_record=record,
                    user=request.user if request.user.is_authenticated else None,
                    action="REJECTED",
                    previous_status=previous_status,
                    new_status="REJECTED",
                    comment=comment,
                )
                result["updated"] += 1

            else:
                result["skipped"] += 1
                result["errors"].append(
                    f"{record.id}: cannot {action} from {previous_status}"
                )

        return Response(result)


class LockView(APIView):
    """
    Transition a single APPROVED record to LOCKED, making it immutable for audit.

    POST /api/records/<uuid:pk>/lock/
    """

    def post(self, request, pk):
        client = request.client
        try:
            record = NormalizedRecord.objects.get(pk=pk, client=client)
        except NormalizedRecord.DoesNotExist:
            return Response({"error": "Record not found."}, status=status.HTTP_404_NOT_FOUND)

        if record.validation_status != "APPROVED":
            return Response(
                {"error": f"Only APPROVED records can be locked. Current: {record.validation_status}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        previous_status = record.validation_status
        record.validation_status = "LOCKED"
        record.save()

        AuditEntry.objects.create(
            normalized_record=record,
            user=request.user if request.user.is_authenticated else None,
            action="LOCKED",
            previous_status=previous_status,
            new_status="LOCKED",
            comment="Record locked for audit.",
        )

        return Response(NormalizedRecordDetailSerializer(record).data)


class StatsView(APIView):
    """
    Return aggregate counts for the dashboard and a list of recent uploads.

    GET /api/stats/
    Returns: { total, by_status, by_scope, by_source, recent_uploads }
    """

    def get(self, request):
        client = request.client
        queryset = NormalizedRecord.objects.filter(client=client)

        status_counts = {
            row["validation_status"]: row["count"]
            for row in queryset.values("validation_status").annotate(count=Count("id"))
        }
        scope_counts = {
            row["scope"]: row["count"]
            for row in queryset.values("scope").annotate(count=Count("id"))
        }
        source_counts = {
            row["source_type"]: row["count"]
            for row in queryset.values("source_type").annotate(count=Count("id"))
        }

        recent_uploads = RawDataSource.objects.filter(client=client).order_by("-uploaded_at")[:10]

        return Response({
            "total": queryset.count(),
            "by_status": status_counts,
            "by_scope": scope_counts,
            "by_source": source_counts,
            "recent_uploads": RawDataSourceSerializer(recent_uploads, many=True).data,
        })
