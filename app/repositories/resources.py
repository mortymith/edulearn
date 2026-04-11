"""
Resource repository for managing educational content.
"""

from datetime import datetime
from typing import Any

from bson import ObjectId

from .base import Repository
from .errors import NotFoundError, ValidationError


class ResourceRepository(Repository):
    """
    Repository for resources collection.
    Handles all content types with specialized methods for each resource type.
    """

    def __init__(self, db, enable_audit=True):
        super().__init__(db, "resources", enable_audit=enable_audit)

    # ==================== Find Methods ====================

    async def find_by_uuid(self, uuid: str) -> dict | None:
        """Find resource by UUID."""
        return await self.find_one({"uuid": uuid})

    async def find_by_type(
        self, resource_type: str, status: str | None = "published", **kwargs
    ) -> list[dict]:
        """Find resources by type."""
        filter = {"resourceType": resource_type}
        if status:
            filter["status"] = status
        return await self.find_many(filter, **kwargs)

    async def find_by_tags(
        self, tags: list[str], match_all: bool = False, **kwargs
    ) -> list[dict]:
        """Find resources by tags."""
        if match_all:
            filter = {"baseMetadata.tags": {"$all": tags}}
        else:
            filter = {"baseMetadata.tags": {"$in": tags}}
        return await self.find_many(filter, **kwargs)

    async def find_published(self, **kwargs) -> list[dict]:
        """Find all published resources."""
        return await self.find_many(
            {"status": "published"}, sort=[("audit.createdAt", -1)], **kwargs
        )

    async def find_pending_review(self, **kwargs) -> list[dict]:
        """Find resources pending review."""
        return await self.find_many({"status": "pending_review"}, **kwargs)

    async def search_resources(
        self, query: str, resource_type: str | None = None, **kwargs
    ) -> list[dict]:
        """Search resources by title or description."""
        filter = {
            "$or": [
                {"baseMetadata.title": {"$regex": query, "$options": "i"}},
                {"baseMetadata.description": {"$regex": query, "$options": "i"}},
            ]
        }
        if resource_type:
            filter["resourceType"] = resource_type

        return await self.find_many(filter, **kwargs)

    # ==================== Video Resources ====================

    async def create_video(
        self,
        title: str,
        url: str,
        duration_seconds: int,
        description: str | None = None,
        thumbnail_url: str | None = None,
        tags: list[str] | None = None,
        is_downloadable: bool = False,
        mime_type: str = "video/mp4",
        file_size: int | None = None,
        metadata: dict | None = None,
    ) -> ObjectId:
        """Create a new video resource."""
        resource = {
            "resourceType": "video",
            "baseMetadata": {
                "title": title,
                "description": description or "",
                "thumbnailUrl": thumbnail_url,
                "tags": tags or [],
            },
            "content": {
                "url": url,
                "mimeType": mime_type,
                "fileSize": file_size,
                "duration": duration_seconds,
                "isDownloadable": is_downloadable,
            },
            "status": "draft",
            "version": "1.0.0",
            "audit": {"createdAt": datetime.now()},
        }

        if metadata:
            resource["metadata"] = metadata

        return await self.insert_one(resource)

    async def update_video_metadata(
        self,
        resource_id: ObjectId,
        title: str | None = None,
        description: str | None = None,
        thumbnail_url: str | None = None,
        tags: list[str] | None = None,
        duration: int | None = None,
    ) -> bool:
        """Update video metadata."""
        update = {}
        if title:
            update["baseMetadata.title"] = title
        if description is not None:
            update["baseMetadata.description"] = description
        if thumbnail_url:
            update["baseMetadata.thumbnailUrl"] = thumbnail_url
        if tags:
            update["baseMetadata.tags"] = tags
        if duration:
            update["content.duration"] = duration

        updated, _ = await self.update_one(
            {"_id": resource_id, "resourceType": "video"}, {"$set": update}
        )
        return updated

    # ==================== PDF Resources ====================

    async def create_pdf(
        self,
        title: str,
        url: str,
        page_count: int,
        description: str | None = None,
        thumbnail_url: str | None = None,
        tags: list[str] | None = None,
        is_downloadable: bool = True,
        file_size: int | None = None,
        metadata: dict | None = None,
    ) -> ObjectId:
        """Create a new PDF resource."""
        resource = {
            "resourceType": "pdf",
            "baseMetadata": {
                "title": title,
                "description": description or "",
                "thumbnailUrl": thumbnail_url,
                "tags": tags or [],
            },
            "content": {
                "url": url,
                "mimeType": "application/pdf",
                "fileSize": file_size,
                "pageCount": page_count,
                "isDownloadable": is_downloadable,
            },
            "status": "draft",
            "version": "1.0.0",
            "audit": {"createdAt": datetime.now()},
        }

        if metadata:
            resource["metadata"] = metadata

        return await self.insert_one(resource)

    # ==================== Quiz Resources ====================

    async def create_quiz(
        self,
        title: str,
        description: str | None = None,
        time_limit_minutes: int | None = None,
        passing_score: int = 70,
        max_attempts: int = 3,
        shuffle_questions: bool = True,
        show_answers: bool = False,
        difficulty: str = "intermediate",
        tags: list[str] | None = None,
        metadata: dict | None = None,
    ) -> ObjectId:
        """Create a new quiz resource."""
        resource = {
            "resourceType": "quiz",
            "baseMetadata": {
                "title": title,
                "description": description or "",
                "tags": tags or [],
            },
            "quizData": {
                "timeLimit": time_limit_minutes,
                "passingScore": passing_score,
                "maxAttempts": max_attempts,
                "shuffleQuestions": shuffle_questions,
                "showAnswers": show_answers,
                "difficulty": difficulty,
                "questions": [],
            },
            "status": "draft",
            "version": "1.0.0",
            "audit": {"createdAt": datetime.now()},
        }

        if metadata:
            resource["metadata"] = metadata

        return await self.insert_one(resource)

    async def add_question(
        self, quiz_id: ObjectId, question_data: dict[str, Any]
    ) -> int:
        """Add a question to a quiz."""
        # Validate question data
        required = ["text", "type"]
        for field in required:
            if field not in question_data:
                raise ValidationError(f"Missing required field: {field}")

        # Validate based on question type
        q_type = question_data["type"]
        if q_type in ["multiple_choice", "true_false"]:
            if "options" not in question_data or not question_data["options"]:
                raise ValidationError(f"Questions of type {q_type} require options")

            # Ensure at least one correct option
            if not any(opt.get("isCorrect", False) for opt in question_data["options"]):
                raise ValidationError("At least one option must be correct")

        # Generate question ID
        question = {"questionId": ObjectId(), **question_data}

        await self.update_one(
            {"_id": quiz_id, "resourceType": "quiz"},
            {"$push": {"quizData.questions": question}},
        )

        return len(question_data.get("options", []))

    async def update_question(
        self, quiz_id: ObjectId, question_id: ObjectId, question_data: dict[str, Any]
    ) -> bool:
        """Update a specific question in a quiz."""
        # Build update document
        update = {}
        for key, value in question_data.items():
            if key not in ["questionId"]:  # Don't allow changing question ID
                update[f"quizData.questions.$[question].{key}"] = value

        updated, _ = await self.update_one(
            {"_id": quiz_id, "resourceType": "quiz"},
            {"$set": update},
            array_filters=[{"question.questionId": question_id}],
        )
        return updated

    async def remove_question(self, quiz_id: ObjectId, question_id: ObjectId) -> bool:
        """Remove a question from a quiz."""
        updated, _ = await self.update_one(
            {"_id": quiz_id, "resourceType": "quiz"},
            {"$pull": {"quizData.questions": {"questionId": question_id}}},
        )
        return updated

    async def get_quiz_questions(
        self, quiz_id: ObjectId, shuffle: bool = False
    ) -> list[dict]:
        """Get all questions for a quiz, optionally shuffled."""
        quiz = await self.find_by_id(quiz_id)
        if not quiz or quiz["resourceType"] != "quiz":
            raise NotFoundError(f"Quiz {quiz_id} not found")

        questions = quiz.get("quizData", {}).get("questions", [])

        if shuffle:
            import random

            questions = random.sample(questions, len(questions))

        return questions

    # ==================== Exercise Resources ====================

    async def create_exercise(
        self,
        title: str,
        description: str,
        initial_code: str | None = None,
        solution_code: str | None = None,
        test_cases: list[dict] | None = None,
        language: str = "python",
        difficulty: str = "intermediate",
        tags: list[str] | None = None,
        metadata: dict | None = None,
    ) -> ObjectId:
        """Create a new coding exercise resource."""
        resource = {
            "resourceType": "exercise",
            "baseMetadata": {
                "title": title,
                "description": description,
                "tags": tags or [],
            },
            "exerciseData": {
                "language": language,
                "difficulty": difficulty,
                "initialCode": initial_code,
                "solutionCode": solution_code,
                "testCases": test_cases or [],
            },
            "status": "draft",
            "version": "1.0.0",
            "audit": {"createdAt": datetime.now()},
        }

        if metadata:
            resource["metadata"] = metadata

        return await self.insert_one(resource)

    async def add_test_case(
        self, exercise_id: ObjectId, test_case: dict[str, Any]
    ) -> bool:
        """Add a test case to an exercise."""
        updated, _ = await self.update_one(
            {"_id": exercise_id, "resourceType": "exercise"},
            {"$push": {"exerciseData.testCases": test_case}},
        )
        return updated

    # ==================== Interactive Resources ====================

    async def create_interactive(
        self,
        title: str,
        interactive_type: str,  # 'simulation', '3d_model', 'timeline', etc.
        configuration: dict[str, Any],
        description: str | None = None,
        thumbnail_url: str | None = None,
        tags: list[str] | None = None,
        metadata: dict | None = None,
    ) -> ObjectId:
        """Create a new interactive resource."""
        resource = {
            "resourceType": "interactive",
            "baseMetadata": {
                "title": title,
                "description": description or "",
                "thumbnailUrl": thumbnail_url,
                "tags": tags or [],
            },
            "interactiveData": {
                "interactiveType": interactive_type,
                "configuration": configuration,
            },
            "status": "draft",
            "version": "1.0.0",
            "audit": {"createdAt": datetime.now()},
        }

        if metadata:
            resource["metadata"] = metadata

        return await self.insert_one(resource)

    # ==================== Audio Resources ====================

    async def create_audio(
        self,
        title: str,
        url: str,
        duration_seconds: int,
        description: str | None = None,
        thumbnail_url: str | None = None,
        tags: list[str] | None = None,
        is_downloadable: bool = True,
        mime_type: str = "audio/mpeg",
        file_size: int | None = None,
        metadata: dict | None = None,
    ) -> ObjectId:
        """Create a new audio resource."""
        resource = {
            "resourceType": "audio",
            "baseMetadata": {
                "title": title,
                "description": description or "",
                "thumbnailUrl": thumbnail_url,
                "tags": tags or [],
            },
            "content": {
                "url": url,
                "mimeType": mime_type,
                "fileSize": file_size,
                "duration": duration_seconds,
                "isDownloadable": is_downloadable,
            },
            "status": "draft",
            "version": "1.0.0",
            "audit": {"createdAt": datetime.now()},
        }

        if metadata:
            resource["metadata"] = metadata

        return await self.insert_one(resource)

    # ==================== Document Resources ====================

    async def create_document(
        self,
        title: str,
        url: str,
        document_type: str,  # 'doc', 'ppt', 'xls', etc.
        page_count: int | None = None,
        description: str | None = None,
        thumbnail_url: str | None = None,
        tags: list[str] | None = None,
        is_downloadable: bool = True,
        file_size: int | None = None,
        metadata: dict | None = None,
    ) -> ObjectId:
        """Create a new document resource."""
        mime_types = {
            "doc": "application/msword",
            "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "ppt": "application/vnd.ms-powerpoint",
            "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
            "xls": "application/vnd.ms-excel",
            "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        }

        resource = {
            "resourceType": "document",
            "baseMetadata": {
                "title": title,
                "description": description or "",
                "thumbnailUrl": thumbnail_url,
                "tags": tags or [],
            },
            "content": {
                "url": url,
                "mimeType": mime_types.get(document_type, "application/octet-stream"),
                "fileSize": file_size,
                "pageCount": page_count,
                "isDownloadable": is_downloadable,
            },
            "documentData": {"documentType": document_type},
            "status": "draft",
            "version": "1.0.0",
            "audit": {"createdAt": datetime.now()},
        }

        if metadata:
            resource["metadata"] = metadata

        return await self.insert_one(resource)

    # ==================== Common Operations ====================

    async def publish(self, resource_id: ObjectId) -> bool:
        """Publish a resource."""
        updated, _ = await self.update_one(
            {"_id": resource_id, "status": {"$in": ["draft", "pending_review"]}},
            {
                "$set": {
                    "status": "published",
                    "audit.publishedAt": datetime.now(),
                    "audit.updatedAt": datetime.now(),
                }
            },
        )
        return updated

    async def archive(self, resource_id: ObjectId) -> bool:
        """Archive a resource."""
        updated, _ = await self.update_one(
            {"_id": resource_id, "status": "published"},
            {"$set": {"status": "archived"}},
        )
        return updated

    async def submit_for_review(self, resource_id: ObjectId) -> bool:
        """Submit a resource for review."""
        updated, _ = await self.update_one(
            {"_id": resource_id, "status": "draft"},
            {"$set": {"status": "pending_review"}},
        )
        return updated

    async def reject(self, resource_id: ObjectId, reason: str) -> bool:
        """Reject a resource during review."""
        updated, _ = await self.update_one(
            {"_id": resource_id, "status": "pending_review"},
            {
                "$set": {
                    "status": "draft",
                    "review.rejectedAt": datetime.now(),
                    "review.rejectionReason": reason,
                }
            },
        )
        return updated

    async def add_tag(self, resource_id: ObjectId, tag: str) -> bool:
        """Add a tag to a resource."""
        updated, _ = await self.update_one(
            {"_id": resource_id}, {"$addToSet": {"baseMetadata.tags": tag}}
        )
        return updated

    async def remove_tag(self, resource_id: ObjectId, tag: str) -> bool:
        """Remove a tag from a resource."""
        updated, _ = await self.update_one(
            {"_id": resource_id}, {"$pull": {"baseMetadata.tags": tag}}
        )
        return updated

    # ==================== Stats Methods ====================

    async def get_resource_stats(self, resource_id: ObjectId) -> dict[str, Any]:
        """Get comprehensive resource statistics."""
        resource = await self.find_by_id(resource_id)
        if not resource:
            raise NotFoundError(f"Resource {resource_id} not found")

        stats = {
            "resource_id": resource_id,
            "type": resource["resourceType"],
            "status": resource["status"],
            "created_at": resource["audit"]["createdAt"],
            "tags": resource.get("baseMetadata", {}).get("tags", []),
            "version": resource.get("version", "1.0.0"),
        }

        # Add type-specific stats
        if resource["resourceType"] == "video":
            stats.update(
                {
                    "duration": resource.get("content", {}).get("duration"),
                    "is_downloadable": resource.get("content", {}).get(
                        "isDownloadable", False
                    ),
                }
            )
        elif resource["resourceType"] == "pdf":
            stats.update(
                {
                    "page_count": resource.get("content", {}).get("pageCount"),
                    "is_downloadable": resource.get("content", {}).get(
                        "isDownloadable", True
                    ),
                }
            )
        elif resource["resourceType"] == "quiz":
            quiz_data = resource.get("quizData", {})
            stats.update(
                {
                    "question_count": len(quiz_data.get("questions", [])),
                    "time_limit": quiz_data.get("timeLimit"),
                    "passing_score": quiz_data.get("passingScore"),
                    "difficulty": quiz_data.get("difficulty"),
                }
            )
        elif resource["resourceType"] == "exercise":
            exercise_data = resource.get("exerciseData", {})
            stats.update(
                {
                    "language": exercise_data.get("language"),
                    "difficulty": exercise_data.get("difficulty"),
                    "test_case_count": len(exercise_data.get("testCases", [])),
                }
            )

        return stats

    async def get_type_breakdown(self) -> dict[str, int]:
        """Get count of resources by type."""
        pipeline = [{"$group": {"_id": "$resourceType", "count": {"$sum": 1}}}]

        results = await self.aggregate(pipeline)
        return {r["_id"]: r["count"] for r in results}

    async def get_popular_tags(self, limit: int = 20) -> list[dict]:
        """Get most frequently used tags."""
        pipeline = [
            {"$unwind": "$baseMetadata.tags"},
            {"$group": {"_id": "$baseMetadata.tags", "count": {"$sum": 1}}},
            {"$sort": {"count": -1}},
            {"$limit": limit},
        ]

        return await self.aggregate(pipeline)

    # ==================== Duplicate Detection ====================

    async def find_duplicates(
        self, title: str, resource_type: str | None = None
    ) -> list[dict]:
        """Find potential duplicate resources by title."""
        filter = {"baseMetadata.title": {"$regex": f"^{title}$", "$options": "i"}}
        if resource_type:
            filter["resourceType"] = resource_type

        return await self.find_many(filter)

    # ==================== Bulk Operations ====================

    async def bulk_update_tags(
        self,
        resource_ids: list[ObjectId],
        tags_to_add: list[str] | None = None,
        tags_to_remove: list[str] | None = None,
    ) -> int:
        """Bulk update tags for multiple resources."""
        operations = []

        if tags_to_add:
            operations.append(
                {"$addToSet": {"baseMetadata.tags": {"$each": tags_to_add}}}
            )

        if tags_to_remove:
            operations.append({"$pullAll": {"baseMetadata.tags": tags_to_remove}})

        if not operations:
            return 0

        # Combine operations
        update = {}
        for op in operations:
            update.update(op)
        return await self.update_many({"_id": {"$in": resource_ids}}, update)

    async def bulk_publish(self, resource_ids: list[ObjectId]) -> int:
        """Publish multiple resources at once."""
        return await self.update_many(
            {
                "_id": {"$in": resource_ids},
                "status": {"$in": ["draft", "pending_review"]},
            },
            {
                "$set": {
                    "status": "published",
                    "audit.publishedAt": datetime.now(),
                    "audit.updatedAt": datetime.now(),
                }
            },
        )
