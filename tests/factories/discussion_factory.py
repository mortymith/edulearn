"""
Discussion factory for generating forum discussion data.

Matches discussion threads, posts, comments, and moderation.
"""

from datetime import timedelta

import factory
from bson import ObjectId
from factory import Faker

from tests.factories.base import BaseFactory, object_id_generator


class DiscussionThreadFactory(BaseFactory):
    """
    Factory for creating discussion thread documents.

    Example:
        thread = DiscussionThreadFactory.build()
        thread = DiscussionThreadFactory.with_posts(count=5)
        thread = DiscussionThreadFactory.pinned()
    """

    class Meta:
        model = dict

    # Core fields
    _id = factory.LazyFunction(object_id_generator)
    courseId = factory.LazyFunction(object_id_generator)
    userId = factory.LazyFunction(object_id_generator)

    # Thread content
    title = Faker("sentence", nb_words=6)
    content = Faker("paragraph", nb_sentences=3)

    # Thread type
    threadType = Faker(
        "random_element",
        elements=["question", "discussion", "announcement", "help", "resource_sharing"],
    )

    # Tags
    tags = factory.LazyFunction(
        lambda: [Faker("word") for _ in range(Faker("random_int", min=0, max=3))]
    )

    # Statistics
    stats = factory.SubFactory(
        "tests.factories.base.BaseFactory",
        views=Faker("random_int", min=0, max=1000),
        posts=Faker("random_int", min=0, max=50),
        likes=Faker("random_int", min=0, max=100),
        lastPostAt=Faker("date_time_this_month") if Faker("boolean") else None,
        lastPostBy=factory.LazyFunction(object_id_generator)
        if Faker("boolean")
        else None,
    )

    # Pinning and locking
    isPinned = False
    isLocked = False
    isSticky = False

    # Moderation
    moderation = factory.SubFactory(
        "tests.factories.base.BaseFactory",
        status=Faker("random_element", elements=["active", "hidden", "deleted"]),
        reported=False,
        reportCount=0,
        reports=[],
    )

    # Timestamps
    createdAt = Faker("date_time_this_month")
    updatedAt = Faker("date_time_this_month")

    @factory.post_generation
    def reports(self, create, extracted, **kwargs):
        """Add reports to the thread."""
        if extracted is not None:
            self.moderation["reports"] = extracted
        elif kwargs.get("with_reports", False):
            count = Faker("random_int", min=1, max=5)
            self.moderation["reports"] = [
                {
                    "reason": Faker(
                        "random_element",
                        elements=["spam", "offensive", "inappropriate"],
                    ),
                    "reportedBy": object_id_generator(),
                    "reportedAt": Faker("date_time_this_month"),
                }
                for _ in range(count)
            ]
            self.moderation["reported"] = True
            self.moderation["reportCount"] = count
        return self.moderation["reports"]

    @classmethod
    def for_course(cls, course_id: ObjectId, **kwargs):
        """Create threads for a specific course."""
        kwargs["courseId"] = course_id
        return cls(**kwargs)

    @classmethod
    def by_user(cls, user_id: ObjectId, **kwargs):
        """Create threads by a specific user."""
        kwargs["userId"] = user_id
        return cls(**kwargs)

    @classmethod
    def question(cls, **kwargs):
        """Create a question thread."""
        kwargs["threadType"] = "question"
        return cls(**kwargs)

    @classmethod
    def announcement(cls, **kwargs):
        """Create an announcement thread."""
        kwargs["threadType"] = "announcement"
        return cls(**kwargs)

    @classmethod
    def discussion(cls, **kwargs):
        """Create a general discussion thread."""
        kwargs["threadType"] = "discussion"
        return cls(**kwargs)

    @classmethod
    def pinned(cls, **kwargs):
        """Create a pinned thread."""
        thread = cls(**kwargs)
        thread.isPinned = True
        return thread

    @classmethod
    def locked(cls, **kwargs):
        """Create a locked thread."""
        thread = cls(**kwargs)
        thread.isLocked = True
        return thread

    @classmethod
    def sticky(cls, **kwargs):
        """Create a sticky thread."""
        thread = cls(**kwargs)
        thread.isSticky = True
        return thread

    @classmethod
    def popular(cls, min_views: int = 500, **kwargs):
        """Create a popular thread."""
        thread = cls(**kwargs)
        thread.stats["views"] = Faker("random_int", min=min_views, max=10000)
        thread.stats["posts"] = Faker("random_int", min=20, max=100)
        thread.stats["likes"] = Faker("random_int", min=50, max=500)
        return thread

    @classmethod
    def with_posts(cls, count: int = 5, **kwargs):
        """Create a thread with posts (requires creating posts separately)."""
        thread = cls(**kwargs)
        thread.stats["posts"] = count
        return thread

    @classmethod
    def reported(cls, **kwargs):
        """Create a reported thread."""
        thread = cls(**kwargs)
        thread.moderation["reported"] = True
        thread.moderation["reportCount"] = Faker("random_int", min=1, max=5)
        thread.moderation["reports"] = [
            {
                "reason": Faker("random_element", elements=["spam", "offensive"]),
                "reportedBy": object_id_generator(),
                "reportedAt": Faker("date_time_this_month"),
            }
            for _ in range(thread.moderation["reportCount"])
        ]
        return thread

    @classmethod
    def hidden(cls, **kwargs):
        """Create a hidden thread."""
        thread = cls(**kwargs)
        thread.moderation["status"] = "hidden"
        return thread


class DiscussionPostFactory(BaseFactory):
    """
    Factory for creating discussion post documents (replies).
    """

    class Meta:
        model = dict

    # Core fields
    _id = factory.LazyFunction(object_id_generator)
    threadId = factory.LazyFunction(object_id_generator)
    userId = factory.LazyFunction(object_id_generator)

    # Parent post (for nested replies)
    parentPostId = None

    # Post content
    content = Faker("paragraph", nb_sentences=2)

    # Statistics
    stats = factory.SubFactory(
        "tests.factories.base.BaseFactory",
        likes=Faker("random_int", min=0, max=50),
        replies=0,  # Will be updated if this post has replies
    )

    # Moderation
    moderation = factory.SubFactory(
        "tests.factories.base.BaseFactory",
        status=Faker("random_element", elements=["active", "hidden", "deleted"]),
        reported=False,
        reportCount=0,
        reports=[],
    )

    # Timestamps
    createdAt = Faker("date_time_this_month")
    updatedAt = Faker("date_time_this_month")

    @classmethod
    def for_thread(cls, thread_id: ObjectId, **kwargs):
        """Create posts for a specific thread."""
        kwargs["threadId"] = thread_id
        return cls(**kwargs)

    @classmethod
    def by_user(cls, user_id: ObjectId, **kwargs):
        """Create posts by a specific user."""
        kwargs["userId"] = user_id
        return cls(**kwargs)

    @classmethod
    def reply_to(cls, post_id: ObjectId, **kwargs):
        """Create a reply to another post."""
        kwargs["parentPostId"] = post_id
        return cls(**kwargs)

    @classmethod
    def helpful(cls, **kwargs):
        """Create a helpful post (marked as solution/answer)."""
        post = cls(**kwargs)
        post.stats["isHelpful"] = True
        post.stats["helpfulCount"] = Faker("random_int", min=5, max=50)
        return post

    @classmethod
    def with_likes(cls, like_count: int = 10, **kwargs):
        """Create a post with likes."""
        post = cls(**kwargs)
        post.stats["likes"] = like_count
        return post

    @classmethod
    def reported(cls, **kwargs):
        """Create a reported post."""
        post = cls(**kwargs)
        post.moderation["reported"] = True
        post.moderation["reportCount"] = Faker("random_int", min=1, max=3)
        return post


class DiscussionThreadWithPostsFactory(DiscussionThreadFactory):
    """
    Factory that creates a thread with associated posts.
    """

    @classmethod
    def create_with_posts(
        cls, thread_collection, post_collection, num_posts: int = 5, **kwargs
    ):
        """Create a thread and its posts in the database."""
        # Create the thread
        thread = cls.build(**kwargs)
        thread_result = thread_collection.insert_one(thread)
        thread["_id"] = thread_result.inserted_id

        # Create posts
        posts = []
        for i in range(num_posts):
            post = DiscussionPostFactory.build(
                threadId=thread["_id"],
                createdAt=thread["createdAt"] + timedelta(minutes=(i + 1) * 5),
            )
            posts.append(post)

        if posts:
            post_collection.insert_many(posts)

        # Update thread stats
        thread["stats"]["posts"] = num_posts
        thread["stats"]["lastPostAt"] = posts[-1]["createdAt"] if posts else None
        thread["stats"]["lastPostBy"] = posts[-1]["userId"] if posts else None

        thread_collection.update_one(
            {"_id": thread["_id"]}, {"$set": {"stats": thread["stats"]}}
        )

        return thread, posts


__all__ = [
    "DiscussionPostFactory",
    "DiscussionThreadFactory",
    "DiscussionThreadWithPostsFactory",
]
