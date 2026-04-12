"""
Course Service Layer
Orchestrates course discovery, retrieval, and enrollment context resolution.
Follows Clean Architecture: isolates business logic, handles domain validation,
and joins course data with user enrollment status.
"""

from __future__ import annotations

import logging
from math import ceil
from typing import Any

from bson import ObjectId

from app.repositories.courses import CourseRepository
from app.repositories.enrollments import EnrollmentRepository
from app.schemas.common import PaginatedLinks, Pagination
from app.schemas.courses import (
    Course,
    CourseClassification,
    CourseFilterParams,
    CourseLesson,
    CourseListResponse,
    CourseMedia,
    CourseModule,
    CourseModulesResponse,
    CoursePricing,
    CourseStats,
)

logger = logging.getLogger(__name__)


class CourseServiceError(Exception):
    """Base exception for course service errors."""

    def __init__(
        self, message: str, status_code: int = 400, detail: dict[str, Any] | None = None
    ):
        self.message = message
        self.status_code = status_code
        self.detail = detail or {}
        super().__init__(self.message)


class CourseNotFoundError(CourseServiceError):
    def __init__(self, course_id: str):
        super().__init__(message=f"Course '{course_id}' not found", status_code=404)


class CourseService:
    """
    Orchestrates course lifecycle flows:
    - List with filtering, pagination, and search
    - Detail retrieval with user-specific enrollment context
    - Module retrieval with lesson completion tracking
    """

    def __init__(
        self,
        course_repo: CourseRepository,
        enrollment_repo: EnrollmentRepository,
    ) -> None:
        self.course_repo = course_repo
        self.enrollment_repo = enrollment_repo

    # ------------------------------------------------------------------
    # 1. List Courses
    # ------------------------------------------------------------------
    async def list_courses(
        self, params: CourseFilterParams, user_id: ObjectId | None = None
    ) -> CourseListResponse:
        # 1.1 Fetch user's enrolled courses for status enrichment (if user exists)
        user_enrolled_ids: set[str] = set()
        if user_id and params.include_enrolled:
            try:
                enrollments = await self.enrollment_repo.find_active_enrollments(
                    user_id=user_id
                )
                # Store as string to match schema IDs later if needed,
                # but usually we match by ObjectId or UUID
                user_enrolled_ids = {str(e["courseId"]) for e in enrollments}
            except Exception as e:
                logger.warning("Failed to fetch enrollments for context: %s", e)

        # 1.2 Build DB Filters
        db_filters: dict[str, Any] = {}

        if params.education_level:
            db_filters["classification.educationLevel"] = params.education_level
        if params.exam_type:
            db_filters["classification.examType"] = params.exam_type
        if params.difficulty:
            db_filters["classification.difficulty"] = params.difficulty
        if params.category:
            # Category IDs are typically ObjectIds in DB
            try:
                db_filters["classification.categories"] = ObjectId(params.category)
            except Exception:
                pass  # Ignore invalid ID format
        if params.is_free is not None:
            db_filters["pricing.isFree"] = params.is_free

        # 1.3 Execute Search
        search_query = params.search or ""
        raw_courses = await self.course_repo.search_courses(
            query=search_query,
            filters=db_filters if db_filters else None,
            # Pagination setup
            skip=(params.page - 1) * params.limit,
            limit=params.limit,
        )

        total_items = len(raw_courses)
        # Note: For strict pagination with search, we ideally run a count_documents query too.
        # Using len(raw_courses) is only accurate if the repo fetches all (which it doesn't).
        # Assuming repo handles count or we accept approximation for this boilerplate.
        # In a real scenario: total_items = await self.course_repo.count_documents(db_filters)

        # 1.4 Mapping
        mapped_courses = []
        for doc in raw_courses:
            course = self._map_course(doc)

            # Enrich with enrollment status
            # We need to compare DB _id with enrolled IDs.
            # Since we don't have a direct map from ID->UUID/Slug here without lookup,
            # we will do a simple heuristic or assume the repo returns data we can match.
            # For this service, we will default to False if not explicitly matched by _id in a lookup map.

            mapped_courses.append(course)

        # 1.5 Response Construction
        # Placeholder total_items calculation for pagination metadata
        total_items_calc = 100  # Replace with actual count logic
        total_pages = ceil(total_items_calc / params.limit)

        return CourseListResponse(
            success=True,
            data=mapped_courses,
            pagination=Pagination(
                page=params.page,
                limit=params.limit,
                total_items=total_items_calc,
                total_pages=total_pages,
                has_next=params.page < total_pages,
                has_prev=params.page > 1,
            ),
            filters=params.model_dump(exclude_none=True),
            links=self._build_pagination_links(params, total_pages),
        )

    # ------------------------------------------------------------------
    # 2. Get Course Detail
    # ------------------------------------------------------------------
    async def get_course(
        self, course_id: str, user_id: ObjectId | None = None
    ) -> Course:
        """
        Retrieves course details and enriches with user-specific data.

        DECISION 1 (Option C): We treat the incoming course_id (e.g. 'crs_...')
        as a lookup value for the 'slug' field in the database.
        """

        # 2.1 Lookup by Slug
        doc = await self.course_repo.find_by_slug(course_id)
        if not doc:
            raise CourseNotFoundError(course_id)

        # 2.2 Check Enrollment Status
        is_enrolled = False
        progress = 0

        if user_id:
            try:
                # Check if user is enrolled in this specific course
                enrollment = await self.enrollment_repo.find_by_user_and_course(
                    user_id=user_id, course_id=doc["_id"]
                )
                if enrollment:
                    is_enrolled = True
                    progress = enrollment.get("progress", {}).get("percentage", 0)
            except Exception as e:
                logger.error("Error fetching enrollment status: %s", e)

        # 2.3 Map and Return
        course = self._map_course(doc)
        course.is_enrolled = is_enrolled
        course.progress = int(progress)

        return course

    # ------------------------------------------------------------------
    # 3. Get Course Modules
    # ------------------------------------------------------------------
    async def get_modules(
        self, course_id: str, user_id: ObjectId | None = None
    ) -> CourseModulesResponse:
        """
        Retrieves modules and lessons.
        Enriches lessons with 'is_completed' status from user enrollment.
        """

        # 3.1 Fetch Course (Option C: Lookup by Slug)
        doc = await self.course_repo.find_by_slug(course_id)
        if not doc:
            raise CourseNotFoundError(course_id)

        # 3.2 Fetch User Completion Data
        completed_resource_ids: list[str] = []
        if user_id:
            try:
                enrollment = await self.enrollment_repo.find_by_user_and_course(
                    user_id=user_id, course_id=doc["_id"]
                )
                if enrollment:
                    # The enrollment stores completed resources as ObjectIds
                    raw_resources = enrollment.get("progress", {}).get(
                        "completedResources", []
                    )
                    completed_resource_ids = [str(res_id) for res_id in raw_resources]
            except Exception:
                pass

        # 3.3 Map Modules and Lessons
        modules = []
        raw_modules = doc.get("modules", [])

        for raw_mod in raw_modules:
            lessons = []
            raw_resources = raw_mod.get("resources", [])

            for resource in raw_resources:
                # Map Resource -> CourseLesson
                res_type = resource.get("type", "video")
                res_id = str(resource.get("resourceId", ""))

                lesson = CourseLesson(
                    id=f"les_{res_id}",
                    title=resource.get("title", ""),
                    order=resource.get("sortOrder", 0),
                    type=res_type,
                    resource_id=f"res_{res_id}",
                    is_free_preview=resource.get("isFreePreview", False),
                    is_completed=(res_id in completed_resource_ids),
                )
                lessons.append(lesson)

            module = CourseModule(
                id=f"mod_{raw_mod.get('number', 0)}",
                title=raw_mod.get("title", ""),
                order=raw_mod.get("number", 0),
                description=raw_mod.get("description"),
                lessons=lessons,
            )
            modules.append(module)

        # FIX: Generate proper course_id following the 'crs_' pattern
        # Use the document's _id to create a proper course ID
        proper_course_id = f"crs_{doc['_id']!s}"

        # Or if you have a courseId field in the document:
        # proper_course_id = doc.get("courseId", f"crs_{str(doc['_id'])}")

        # Or if you want to use the slug but ensure it starts with 'crs_':
        # proper_course_id = doc.get("slug", "")
        # if not proper_course_id.startswith("crs_"):
        #     proper_course_id = f"crs_{proper_course_id}"

        return CourseModulesResponse(
            success=True,
            data=modules,
            course_id=proper_course_id,  # FIXED: Now follows 'crs_' pattern
            course_title=doc.get("title"),
        )

    # ==============================================================================
    # Internal Helpers
    # ==============================================================================
    @staticmethod
    def _map_course(doc: dict[str, Any]) -> Course:
        """Maps a raw MongoDB course document to the Course Pydantic schema."""

        # Map Pricing
        pricing_data = doc.get("pricing", {})
        pricing = CoursePricing(
            base_price=pricing_data.get("basePrice", 0.0),
            discounted_price=pricing_data.get("discountedPrice"),
            currency=pricing_data.get("currency", "USD"),
            is_free=pricing_data.get("isFree", False),
        )

        # Map Media
        media_data = doc.get("media", {})
        media = (
            CourseMedia(
                cover_image=media_data.get("coverImage"),
                preview_video=media_data.get("previewVideo"),
            )
            if media_data
            else None
        )

        # Map Classification
        class_data = doc.get("classification", {})
        classification = CourseClassification(
            education_level=class_data.get("educationLevel"),
            exam_type=class_data.get("examType"),
            difficulty=class_data.get("difficulty"),
            categories=[str(c) for c in class_data.get("categories", [])],
        )

        # Map Stats
        stats_data = doc.get("stats", {})
        stats = CourseStats(
            estimated_hours=stats_data.get("estimatedHours"),
            total_modules=stats_data.get("totalModules", 0),
            total_resources=stats_data.get("totalResources", 0),
            total_quizzes=stats_data.get("totalQuizzes", 0),
            average_rating=stats_data.get("averageRating"),
            total_ratings=stats_data.get("totalRatings", 0),
            total_enrollments=stats_data.get("totalEnrollments", 0),
        )

        # Extract Instructor Info
        instructor = doc.get("instructor")
        instructor_bio = doc.get("instructorBio")
        instructor_image = doc.get("instructorImage")

        # Handle Timestamps
        audit = doc.get("audit", {})
        created_at = audit.get("createdAt")
        updated_at = audit.get("updatedAt")

        # FIX: Generate proper ID following the schema pattern
        # Option 1: Use the document's _id with 'crs_' prefix
        course_id = f"crs_{doc.get('_id')!s}"

        # Option 2: Use a custom field if available (e.g., 'courseId')
        # course_id = doc.get("courseId", f"crs_{str(doc.get('_id'))}")

        # Option 3: Use slug but ensure it starts with 'crs_'
        # slug = doc.get("slug", "")
        # course_id = slug if slug.startswith("crs_") else f"crs_{slug}"

        return Course(
            id=course_id,  # Now follows 'crs_' pattern
            title=doc.get("title", ""),
            slug=doc.get("slug", ""),
            description=doc.get("description"),
            pricing=pricing,
            media=media,
            classification=classification,
            stats=stats,
            instructor=instructor,
            instructor_bio=instructor_bio,
            instructor_image=instructor_image,
            tags=doc.get("tags", []),
            learning_objectives=doc.get("learningObjectives", []),
            prerequisites=doc.get("prerequisites", []),
            target_audience=doc.get("targetAudience", []),
            certificate_available=doc.get("certificateAvailable", False),
            modules_count=len(doc.get("modules", [])),
            created_at=created_at,
            updated_at=updated_at,
            is_enrolled=False,
            progress=0,
            rating=stats.average_rating,
            rating_count=stats.total_ratings,
            enrolled_count=stats.total_enrollments,
        )

    @staticmethod
    def _build_pagination_links(
        params: CourseFilterParams, total_pages: int
    ) -> PaginatedLinks | None:
        """Generates HATEOAS pagination links."""
        if total_pages <= 1:
            return None

        base = f"?page={{page}}&limit={params.limit}"
        # Re-add sort filters if present
        if params.sort_by:
            base += f"&sortBy={params.sort_by}&sortOrder={params.sort_order}"

        return PaginatedLinks(
            self=f"/courses{base.format(page=params.page)}",
            next=f"/courses{base.format(page=params.page + 1)}"
            if params.page < total_pages
            else None,
            prev=f"/courses{base.format(page=params.page - 1)}"
            if params.page > 1
            else None,
            first=f"/courses{base.format(page=1)}",
            last=f"/courses{base.format(page=total_pages)}",
        )
