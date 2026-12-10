from rest_framework import status, viewsets
from rest_framework.exceptions import APIException, NotFound, PermissionDenied, ValidationError
from rest_framework.response import Response

from apps.common.supabase import SupabaseAPIError, SupabaseClient


class SupabaseViewSet(viewsets.ViewSet):
    table = None
    serializer_class = None
    filterset_fields = ()
    search_fields = ()
    ordering_fields = ()
    read_only = False
    page_size = 25
    max_page_size = 100

    @property
    def client(self):
        return SupabaseClient()

    @property
    def access_token(self):
        return self.request.auth

    def call_supabase(self, operation, *args, **kwargs):
        try:
            return operation(*args, **kwargs)
        except SupabaseAPIError as exc:
            self.raise_supabase_error(exc)

    @staticmethod
    def raise_supabase_error(exc):
        if exc.status_code in {400, 409, 422}:
            raise ValidationError({"detail": exc.message}) from exc
        if exc.status_code == 401:
            raise PermissionDenied("Supabase rejected this access token.") from exc
        if exc.status_code == 403:
            raise PermissionDenied("You do not have permission to change this record.") from exc
        if exc.status_code == 404:
            raise NotFound("Record not found.") from exc
        error = APIException("Supabase data service is unavailable.")
        error.status_code = 502 if exc.status_code < 500 else exc.status_code
        raise error from exc

    def query_params(self, request):
        params = {"select": "*"}
        for field in self.filterset_fields:
            value = request.query_params.get(field)
            if value is not None:
                params[field] = f"eq.{value}"

        search = request.query_params.get("search", "").strip()
        if search and self.search_fields:
            search = search.replace(",", "").replace("(", "").replace(")", "").replace("*", "")
            conditions = ",".join(f"{field}.ilike.*{search}*" for field in self.search_fields)
            params["or"] = f"({conditions})"

        ordering = request.query_params.get("ordering", "")
        if ordering:
            terms = []
            for term in ordering.split(","):
                field = term.lstrip("-")
                if field in self.ordering_fields:
                    terms.append(f"{field}.{ 'desc' if term.startswith('-') else 'asc' }")
            if terms:
                params["order"] = ",".join(terms)

        page = self._positive_int(request.query_params.get("page"), 1)
        page_size = min(self._positive_int(request.query_params.get("page_size"), self.page_size), self.max_page_size)
        params["limit"] = str(page_size)
        params["offset"] = str((page - 1) * page_size)
        return params, page, page_size

    @staticmethod
    def _positive_int(value, default):
        try:
            number = int(value)
        except (TypeError, ValueError):
            return default
        return number if number > 0 else default

    def list(self, request):
        params, page, page_size = self.query_params(request)
        rows, headers = self.call_supabase(
            self.client.select,
            self.access_token,
            self.table,
            params,
            count=True,
            return_headers=True,
        )
        content_range = next(
            (
                value
                for key, value in headers.items()
                if key.lower() == "content-range"
            ),
            "*/0",
        )
        try:
            total = int(content_range.rsplit("/", 1)[1])
        except (ValueError, IndexError):
            total = len(rows)
        serializer = self.serializer_class(rows, many=True)
        return Response(
            {
                "count": total,
                "next": page + 1 if page * page_size < total else None,
                "previous": page - 1 if page > 1 else None,
                "results": serializer.data,
            }
        )

    def retrieve(self, request, pk=None):
        rows = self.call_supabase(
            self.client.select,
            self.access_token,
            self.table,
            {"select": "*", "id": f"eq.{pk}", "limit": "1"},
        )
        if not rows:
            raise NotFound("Record not found.")
        return Response(self.serializer_class(rows[0]).data)

    def create(self, request):
        if self.read_only:
            return Response(status=status.HTTP_405_METHOD_NOT_ALLOWED)
        serializer = self.serializer_class(data=request.data)
        serializer.is_valid(raise_exception=True)
        values = self.prepare_create(serializer.validated_data)
        rows = self.call_supabase(self.client.insert, self.access_token, self.table, values)
        if not rows:
            raise APIException("Supabase did not return the created record.")
        return Response(self.serializer_class(rows[0]).data, status=status.HTTP_201_CREATED)

    def partial_update(self, request, pk=None):
        if self.read_only:
            return Response(status=status.HTTP_405_METHOD_NOT_ALLOWED)
        serializer = self.serializer_class(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        values = self.prepare_update(serializer.validated_data)
        rows = self.call_supabase(
            self.client.update,
            self.access_token,
            self.table,
            {"id": f"eq.{pk}"},
            values,
        )
        if not rows:
            raise NotFound("Record not found.")
        return Response(self.serializer_class(rows[0]).data)

    def prepare_create(self, values):
        return [values]

    def prepare_update(self, values):
        return values
