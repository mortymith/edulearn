"""
Resource Service Layer
Orchestrates resource discovery, access control, contribution, and administration.
Follows Clean Architecture: isolates business rules, handles domain validation,
and delegates data persistence to the repository layer.
"""

from __future__ import annotations

import logging
import re
from datetime import UTC, datetime
from math import ceil
from typing import Any

from bson import ObjectId

from app.core.settings import settings
from app.repositories.enrollments import EnrollmentRepository
from app.repositories.resources import ResourceRepository
from app.repositories.users import UserRepository
from app.schemas.common import PaginatedLinks, Pagination
from app.schemas.resources import (
    ContributionData,
    Resource,
    ResourceContribution,
    ResourceContributionResponse,
    ResourceDetail,
    ResourceFilterParams,
    ResourceListResponse,
)

logger = logging.getLogger(__name__)

# ==============================================================================
# Domain Exceptions (Mapped to RFC 7807 ProblemDetail by Global Exception Handlers)
# ==============================================================================


class ResourceServiceError(Exception):
    """Base exception for resource service domain errors."""

    def __init__(
        self,
        message: str,
        status_code: int = 400,
        detail: dict[str, Any] | None = None,
    ):
        self.message = message
        self.status_code = status_code
        self.detail = detail or {}
        super().__init__(self.message)


class ResourceNotFoundError(ResourceServiceError):
    def __init__(self, resource_id: str | None = None):
        msg = (
            f"Resource not found: {resource_id}"
            if resource_id
            else "Resource not found"
        )
        super().__init__(message=msg, status_code=404)


class AccessDeniedError(ResourceServiceError):
    def __init__(self, reason: str = "Insufficient access rights"):
        super().__init__(message=reason, status_code=403)


class ContributionError(ResourceServiceError):
    def __init__(
        self,
        message: str = "File size exceeds maximum limit or missing required data",
        status_code: int = 400,
    ):
        super().__init__(message=message, status_code=status_code)


# ==============================================================================
# Service Implementation
# ==============================================================================


class ResourceService:
    """
    Orchestrates resource lifecycle flows:
    - List with advanced filtering, sorting, pagination, and search
    - Detail retrieval with access-type validation
    - User contributions (pending review flow)
    - Administrative deletion
    """

    def __init__(
        self,
        resource_repo: ResourceRepository,
        enrollment_repo: EnrollmentRepository,
        user_repo: UserRepository | None = None,
    ) -> None:
        self.resource_repo = resource_repo
        self.enrollment_repo = enrollment_repo
        self.user_repo = user_repo

    # ------------------------------------------------------------------
    # 1. List Resources  (GET /resources)
    # ------------------------------------------------------------------
    async def list_resources(
        self, params: ResourceFilterParams, user_id: ObjectId | None = None
    ) -> ResourceListResponse:
        # 1.1 Build MongoDB filter
        db_filter: dict[str, Any] = {"status": "published"}

        if params.education_level:
            db_filter["classification.educationLevel"] = params.education_level
        if params.exam_type:
            db_filter["classification.examType"] = params.exam_type
        if params.course_id:
            # FIXED: remove 'crs_' prefix correctly to get the hex string for ObjectId
            clean_course_id = params.course_id.replace("crs_", "")
            db_filter["classification.courseId"] = ObjectId(clean_course_id)
        if params.resource_type:
            db_filter["resourceType"] = params.resource_type
        if params.subject:
            db_filter["classification.subject"] = {
                "$regex": re.escape(params.subject),
                "$options": "i",
            }
        if params.difficulty:
            db_filter["classification.difficulty"] = params.difficulty
        if params.access_type:
            db_filter["baseMetadata.accessType"] = params.access_type
        if params.tags:
            db_filter["baseMetadata.tags"] = {"$all": params.tags}

        # 1.2 Search parsing & application
        if params.search:
            parsed_query = self._parse_search_query(params.search)
            if parsed_query:
                db_filter["$or"] = [
                    {
                        "baseMetadata.title": {
                            "$regex": re.escape(parsed_query),
                            "$options": "i",
                        }
                    },
                    {
                        "baseMetadata.description": {
                            "$regex": re.escape(parsed_query),
                            "$options": "i",
                        }
                    },
                ]

        # 1.3 Pagination & Sorting setup
        skip = (params.page - 1) * params.limit
        sort_field = self._map_sort_field(params.sort_by)
        sort_order = 1 if params.sort_order == "asc" else -1

        # 1.4 Execute Queries
        # FIXED: count_documents -> count
        total_items = await self.resource_repo.count(db_filter)
        raw_resources = await self.resource_repo.find_many(
            db_filter, skip=skip, limit=params.limit, sort=[(sort_field, sort_order)]
        )

        # 1.5 Map & Build Response
        mapped_resources = [
            self._map_to_resource(
                doc, user_id=user_id, include_bookmarked=params.include_bookmarked
            )
            for doc in raw_resources
        ]
        total_pages = ceil(total_items / params.limit) if total_items > 0 else 0

        pagination = Pagination(
            page=params.page,
            limit=params.limit,
            total_items=total_items,
            total_pages=total_pages,
            has_next=params.page < total_pages,
            has_prev=params.page > 1,
        )

        links = self._build_pagination_links(params, total_pages)

        return ResourceListResponse(
            success=True,
            data=mapped_resources,
            pagination=pagination,
            filters=params.model_dump(exclude_none=True),
            links=links,
        )

    # ------------------------------------------------------------------
    # 2. Get Resource  Detail (GET /resources/{resourceId})
    # ------------------------------------------------------------------
    async def get_resource(
        self, resource_id: ObjectId, user_id: ObjectId
    ) -> ResourceDetail:
        doc = await self.resource_repo.find_by_id(resource_id)
        if not doc or doc.get("status") != "published":
            raise ResourceNotFoundError(str(resource_id))

        # Access Control
        await self._validate_access(doc, user_id)

        return self._map_to_detail(doc, user_id=user_id)

    # ------------------------------------------------------------------
    # 3. Contribute Resource (POST /resources/contributions)
    # ------------------------------------------------------------------
    async def contribute_resource(
        self, contribution: ResourceContribution, contributor_id: ObjectId
    ) -> ResourceContributionResponse:
        # 3.1 File size validation (if file uploaded)
        if contribution.file and len(contribution.file) > settings.MAX_FILE_SIZE_BYTES:
            raise ContributionError(
                "File exceeds maximum allowed size (100MB)", status_code=413
            )

        # 3.2 Determine resource type creation method
        now = datetime.now(UTC)
        resource_doc: dict[str, Any] = {
            "resourceType": contribution.type,
            "baseMetadata": {
                "title": contribution.title,
                "description": contribution.description or "",
                "tags": contribution.tags or [],
                "accessType": "premium",  # Default for user contributions
                "subject": contribution.subject,
            },
            "classification": {
                "educationLevel": contribution.education_level,
                "examType": contribution.exam_type,
                # FIXED: remove 'crs_' prefix correctly
                "courseId": ObjectId(contribution.course_id.replace("crs_", ""))
                if contribution.course_id
                else None,
            },
            "content": {
                "url": str(contribution.external_url)
                if contribution.external_url
                else None,
                "isDownloadable": True,
            },
            "status": "pending_review",
            "version": "1.0.0",
            "metadata": {
                "contributedBy": contributor_id,
                "license": contribution.license,
                "reviewNotes": contribution.notes,
            },
            "audit": {"createdAt": now, "updatedAt": now},
        }

        contribution_id = await self.resource_repo.insert_one(resource_doc)

        return ResourceContributionResponse(
            success=True,
            message="Resource submitted for review",
            data=ContributionData(
                contribution_id=f"cont_{contribution_id}",
                status="pending",
                estimated_review_time="48 hours",
                tracking_url=f"{settings.API_BASE_URL}/contributions/cont_{contribution_id}",
            ),
        )

    # ------------------------------------------------------------------
    # 4. Delete Resource (DELETE /resources/{resourceId})
    # ------------------------------------------------------------------
    async def delete_resource(self, resource_id: ObjectId, requester_role: str) -> None:
        if requester_role != "admin":
            raise AccessDeniedError("Only administrators can delete resources")

        doc = await self.resource_repo.find_by_id(resource_id)
        if not doc:
            raise ResourceNotFoundError(str(resource_id))

        await self.resource_repo.delete_by_id(resource_id)

    # ==============================================================================
    # Internal Helpers
    # ==============================================================================
    @staticmethod
    def _parse_search_query(raw_query: str) -> str:
        """
        Parses advanced search syntax into a clean keyword string for repository regex queries.
        Handles: "exact phrase", +required, -excluded, field:value
        """
        # Remove exact match quotes
        cleaned = re.sub(r'"([^"]+)"', r"\1", raw_query)
        # Remove boolean operators (+/-)
        cleaned = re.sub(r"\+([^\s]+)", r"\1", cleaned)
        cleaned = re.sub(r"-([^\s]+)", " ", cleaned)
        # Remove field-specific prefixes (e.g., subject:math -> math)
        cleaned = re.sub(r"[a-zA-Z_]+:([^\s]+)", r"\1", cleaned)

        # Strip extra whitespace and return
        return " ".join(cleaned.split())

    @staticmethod
    def _map_sort_field(field: str) -> str:
        """Maps OpenAPI sort fields to MongoDB document paths."""
        mapping = {
            "title": "baseMetadata.title",
            "createdAt": "audit.createdAt",
            "popularity": "stats.totalViews",  # Assumes stats aggregation or indexed field
            "rating": "stats.averageRating",
            "relevance": "baseMetadata.title",
        }
        return mapping.get(field, "audit.createdAt")

    async def _validate_access(self, resource_doc: dict, user_id: ObjectId) -> None:
        """Enforces accessType rules (free, premium, enrolled_only)."""
        access_type = resource_doc.get("baseMetadata", {}).get("accessType", "free")

        if access_type == "enrolled_only":
            course_id = resource_doc.get("classification", {}).get("courseId")
            if not course_id:
                raise AccessDeniedError(
                    "Course association required for enrolled-only resources"
                )

            # FIXED: await async enrollment check
            active_enrollments = await self.enrollment_repo.find_many(
                {"userId": user_id, "courseId": course_id, "status": "active"}
            )

            is_enrolled = len(active_enrollments) > 0
            if not is_enrolled:
                raise AccessDeniedError("Enrollment required to access this resource")

        elif access_type == "premium":
            # FIXED: Implement user tier check via UserRepo
            if self.user_repo:
                user = await self.user_repo.find_by_id(user_id)
                if not user:
                    raise AccessDeniedError("User not found")

                # Check subscription or role (e.g., is_premium or role == 'admin')
                # Assuming a 'subscription' field or similar based on typical patterns
                # or role based access if explicit subscription not modeled in user schema yet.
                has_premium_access = user.get("role") in [
                    "admin",
                    "premium_user",
                ] or user.get("is_premium", False)

                if not has_premium_access:
                    raise AccessDeniedError(
                        "Premium subscription required to access this resource"
                    )

    def _map_to_resource(
        self,
        doc: dict,
        user_id: ObjectId | None = None,
        include_bookmarked: bool = False,
    ) -> Resource:
        """Maps a raw MongoDB resource document to a Pydantic Resource schema."""
        base = doc.get("baseMetadata", {})
        audit = doc.get("audit", {})
        stats = doc.get("stats", {})

        course_obj = doc.get("classification", {}).get("courseId")
        course_id_str = f"crs_{course_obj}" if course_obj else None

        return Resource(
            id=f"res_{doc['_id']}",
            title=base.get("title", ""),
            description=base.get("description"),
            type=doc.get("resourceType"),
            education_level=doc.get("classification", {}).get("educationLevel"),
            exam_type=doc.get("classification", {}).get("examType"),
            subject=base.get("subject"),
            course_id=course_id_str,
            tags=base.get("tags", []),
            thumbnail=base.get("thumbnailUrl"),
            file_size=doc.get("content", {}).get("fileSize"),
            duration=doc.get("content", {}).get("duration"),
            pages=doc.get("content", {}).get("pageCount"),
            author=doc.get("metadata", {}).get("author"),
            version=doc.get("version", "1.0.0"),
            created_at=audit.get("createdAt"),
            updated_at=audit.get("updatedAt"),
            popularity=stats.get("totalViews", 0),
            rating=stats.get("averageRating"),
            rating_count=stats.get("totalRatings", 0),
            is_bookmarked=False,  # Would join with user_bookmarks collection
            is_downloaded=False,  # Would join with user_offline_content
            access_type=base.get("accessType", "free"),
            difficulty=doc.get("classification", {}).get("difficulty"),
            language=doc.get("language", "en"),
        )

    def _map_to_detail(self, doc: dict, user_id: ObjectId) -> ResourceDetail:
        """Extends base mapping to ResourceDetail with prerequisites, metadata, etc."""
        base_resource = self._map_to_resource(doc, user_id=user_id)
        # In production, fetch related resources, reviews, and content sections
        return ResourceDetail(
            **base_resource.model_dump(),
            content=[],
            prerequisites=[],
            related_resources=[],
            reviews=[],
            metadata=None,
            download_formats=[],
        )

    @staticmethod
    def _build_pagination_links(
        params: ResourceFilterParams, total_pages: int
    ) -> PaginatedLinks | None:
        """Generates HATEOAS pagination links."""
        if total_pages <= 1:
            return None

        base = f"?page={{page}}&limit={params.limit}"
        return PaginatedLinks(
            self=f"/resources{base.format(page=params.page)}",
            next=f"/resources{base.format(page=params.page + 1)}"
            if params.page < total_pages
            else None,
            prev=f"/resources{base.format(page=params.page - 1)}"
            if params.page > 1
            else None,
            first=f"/resources{base.format(page=1)}",
            last=f"/resources{base.format(page=total_pages)}",
        )
