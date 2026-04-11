# EduLearn MongoDB Repository Layer
A production-grade Python repository pattern implementation for MongoDB, designed for the EduLearn educational platform. This library provides a clean, type-safe, and maintainable way to interact with MongoDB collections following domain-driven design principles.

🐍 Python 3.11+ | 🍃 MongoDB 4.4+ | 🔁 pymongo>=4.8.0 (Native Async)

📚 **Table of Contents**
- [Why This Repository Layer?](#why-this-repository-layer)
- [Features at a Glance](#features-at-a-glance)
- [Quick Start (5 Minutes)](#quick-start-5-minutes)
- [Core Concepts](#core-concepts)
- [Repository Reference](#repository-reference)
- [Advanced Usage](#advanced-usage)
- [Error Handling](#error-handling)
- [Best Practices](#best-practices)
- [Performance Optimization](#performance-optimization)
- [Testing](#testing)
- [FAQ](#faq)
- [API Reference](#api-reference)

## Why This Repository Layer?
Building applications with MongoDB often leads to scattered database logic, inconsistent error handling, and duplicated code. This repository layer solves these problems by providing:
- Consistent patterns for all database operations
- Production-ready error handling with detailed context
- Type safety with full Python type hints
- Testability through clean separation of concerns
- Performance optimizations built-in (connection pooling, retries, bulk operations)
- **Native async/await support** for non-blocking event loops

## Features at a Glance
```
┌─────────────────────────────────────────────────────────┐
│                    Core Features                         │
├─────────────────────────────────────────────────────────┤
│ ✓ Abstract base repository with common CRUD             │
│ ✓ Collection-specific repositories for 10+ entities     │
│ ✓ Automatic audit fields (created/updated timestamps)   │
│ ✓ Comprehensive error hierarchy with context            │
│ ✓ Connection retry with exponential backoff             │
│ ✓ Transaction support with async context managers       │
│ ✓ Bulk operations with partial failure handling         │
│ ✓ Cursor-based pagination for scalable queries          │
│ ✓ Structured logging throughout                         │
│ ✓ Factory pattern for centralized management            │
│ ✓ Fully async-native using pymongo>=4.8.0               │
└─────────────────────────────────────────────────────────┘
```

## Quick Start (5 Minutes)

### 1. Basic Setup
```python
import asyncio
from pymongo import AsyncMongoClient
from repositories.factories import init_repository_factory

async def setup():
    # Connect to MongoDB using the native async client
    async with AsyncMongoClient('mongodb://localhost:27017') as client:
        db = client['edulearn']
        
        # Initialize the repository factory
        factory = init_repository_factory(db)
        return factory

# Run setup
factory = asyncio.run(setup())
```

### 2. Your First Operations
```python
import asyncio
from datetime import datetime
from bson import ObjectId

async def quick_example(factory):
    users = factory.users
    courses = factory.courses
    enrollments = factory.enrollments
    
    # 1. Create a user
    user_id = await users.insert_one({
        'phoneNumber': '+1234567890',
        'passwordHash': 'hashed_123',
        'role': 'student',
        'name': {'first': 'Alex', 'last': 'Johnson', 'display': 'Alex Johnson'},
        'timestamps': {'created': datetime.now()},
        'status': 'active'
    })
    print(f"✅ Created user: {user_id}")
    
    # 2. Find the user by phone
    user = await users.find_by_phone('+1234567890')
    print(f"✅ Found user: {user['name']['display']}")
    
    # 3. Create a course
    course_id = await courses.insert_one({
        'title': 'Python for Beginners',
        'slug': 'python-beginners',
        'description': 'Learn Python from scratch',
        'classification': {'difficulty': 'beginner'},
        'pricing': {'isFree': True},
        'status': 'published'
    })
    print(f"✅ Created course: {course_id}")
    
    # 4. Enroll the user
    enrollment_id = await enrollments.enroll_user(user_id, course_id)
    print(f"✅ Enrolled user in course")
    
    # 5. Check user's enrollments
    user_enrollments = await enrollments.find_by_user(user_id)
    print(f"✅ User has {len(user_enrollments)} enrollment(s)")

# Run example
asyncio.run(quick_example(factory))
```

## Core Concepts

### The Repository Pattern
Each collection has its own repository class that inherits from a base `Repository` class. This provides:
- Consistent API across all collections
- Encapsulation of database logic
- Testability through dependency injection
- Separation of concerns between data access and business logic

```
┌─────────────────┐     ┌─────────────────┐
│   BaseRepository│     │  Your Business  │
│   (Abstract)    │────▶│     Logic       │
└─────────────────┘     └─────────────────┘
         ▲
         │
    ┌────┴────┐
    │         │
┌─────────┐ ┌─────────┐
│ UserRepo│ │CourseRepo│
└─────────┘ └─────────┘
```

### The Factory Pattern
The `RepositoryFactory` centralizes repository creation and management:
```python
# Instead of creating repositories manually:
# users = UserRepository(db)
# courses = CourseRepository(db)

# Use the factory:
factory = RepositoryFactory(db)
users = factory.users
courses = factory.courses
# Ensures singletons and consistent configuration
```

### Error Handling Hierarchy
All repository methods use a consistent error hierarchy:
```
RepositoryError (base)
├── ConnectionError
├── ValidationError
├── DuplicateKeyError
├── NotFoundError
├── BulkOperationError
├── OptimisticLockError
└── TransactionError
```

## Repository Reference

### 1. UserRepository 👤
```python
users = factory.users

user = await users.find_by_phone('+1234567890')
user = await users.find_by_email('alex@example.com')
students = await users.find_by_role('student')

await users.register_device(user_id, {
    'deviceId': 'iphone-13-pro',
    'type': 'mobile',
    'model': 'iPhone 13 Pro',
    'pushToken': 'expo-abc123'
})

await users.update_last_login(user_id, '192.168.1.100', 'iphone-13-pro')
stats = await users.get_user_stats(user_id)

await users.soft_delete(user_id)
```

### 2. CourseRepository 📚
```python
courses = factory.courses

course = await courses.find_by_slug('python-beginners')
published = await courses.find_published(limit=10)
results = await courses.search_courses('python', filters={'classification.difficulty': 'beginner'})

module_number = await courses.add_module(course_id, {
    'title': 'Introduction to Python',
    'estimatedMinutes': 45
})

await courses.update_rating(course_id, 4.5)
await courses.publish_course(course_id, published_by=user_id)

validation = await courses.validate_module_structure(course_id)
```

### 3. EnrollmentRepository 📝
```python
enrollments = factory.enrollments

enrollment_id = await enrollments.enroll_user(
    user_id, course_id,
    purchase_data={'type': 'one_time', 'amount': 49.99, 'currency': 'USD', 'status': 'completed'}
)

progress = await enrollments.update_progress(
    enrollment_id, resource_id=video_resource_id, study_time_seconds=300
)
print(f"Progress: {progress['percentage']:.1f}%")

await enrollments.mark_completed(enrollment_id)
await enrollments.generate_certificate(enrollment_id, certificate_url='https://storage.example.com/cert.pdf')

stats = await enrollments.get_user_enrollment_stats(user_id)
```

### 4. ProgressBucketRepository 📊
```python
progress = factory.progress

await progress.track_progress(
    user_id=user_id, enrollment_id=enrollment_id, course_id=course_id,
    resource_id=resource_id, event_type='view', value=1.0,
    metadata={'position': 120}
)

timeline = await progress.get_user_progress_over_time(user_id, course_id)
streak = await progress.get_user_learning_streak(user_id)

deleted = await progress.cleanup_old_data(days_to_keep=90)
```

### 5. AIInteractionRepository 🤖
```python
ai = factory.ai

interaction_id = await ai.track_interaction(
    user_id=user_id, session_id='chat-123', query='How do I declare a variable?',
    response='x = 5', model_used='gpt-4', tokens_used=45, response_time_ms=850
)

await ai.track_feedback(interaction_id, rating=5, feedback_text='Very helpful!')
session_history = await ai.get_session_history('chat-123')
```

### 6. AchievementRepository 🏆
```python
achievements = factory.achievements

result = await achievements.track_progress(user_id, 'course_completion', increment=1)
if result['earned_count'] > 0:
    print(f"🏆 Achievement unlocked!")

stats = await achievements.get_user_stats(user_id)
leaderboard = await achievements.get_leaderboard(limit=10)
```

### 7. RecommendationRepository 🎯
```python
recs = factory.recommendations

await recs.save_recommendations(user_id, [
    {'courseId': course_id_1, 'type': 'collaborative', 'score': 0.95, 'reason': 'Similar users loved this'}
], ttl_days=7)

top_recs = await recs.get_top_recommendations(user_id, limit=5, exclude_enrolled=True)
await recs.record_click(user_id, top_recs[0]['courseId'])

effectiveness = await recs.get_recommendation_effectiveness(days=30)
```

### 8. NotificationRepository 🔔
```python
notifications = factory.notifications

notif_id = await notifications.create_notification(
    user_id=user_id, notification_type='course_update',
    title='New Content!', body='Module 3 added', data={'course_id': course_id}, expires_in_days=30
)

await notifications.mark_as_read(notif_id)
await notifications.mark_all_as_read(user_id)

unsent = await notifications.find_unsent()
for notif in unsent:
    await send_notification(notif)
    await notifications.mark_as_sent(notif['_id'])
```

### 9. OfflineContentRepository 📱
```python
offline = factory.offline

download_id = await offline.track_download(
    user_id=user_id, resource_id=video_id,
    device_info={'deviceId': 'iphone-13-pro', 'type': 'mobile'},
    file_info={'path': '/local/video.mp4', 'size': 250_000_000},
    expires_in_days=30
)

await offline.update_last_accessed(download_id)
await offline.refresh_expiry(download_id, additional_days=30)
```

## Advanced Usage

### Transactions
For operations that need to be atomic across multiple collections:
```python
async def purchase_course(user_id: ObjectId, course_id: ObjectId, payment_id: str):
    """Atomic course purchase with enrollment creation."""
    async with factory.users.transaction() as session:
        try:
            enrollment_id = await factory.enrollments.enroll_user(
                user_id, course_id,
                purchase_data={'type': 'one_time', 'status': 'pending', 'purchaseId': ObjectId(payment_id)}
            )
            await factory.courses.increment_enrollment_count(course_id)
            await factory.notifications.create_notification(
                user_id, 'purchase_confirmation', 'Purchase Successful!',
                'You are now enrolled.', session=session
            )
            return enrollment_id
        except Exception as e:
            # Transaction automatically aborts
            raise
```

### Bulk Operations with Error Handling
```python
try:
    result = await factory.users.bulk_write([
        pymongo.UpdateOne({'_id': user_id1}, {'$set': {'status': 'suspended'}}),
        pymongo.UpdateOne({'_id': user_id2}, {'$set': {'status': 'suspended'}})
    ], ordered=False)
    
    print(f"Modified: {result.modified_count}")
except BulkOperationError as e:
    print(f"Partial failure: {e.successful} succeeded, {e.failed} failed")
```

### Cursor-Based Pagination
```python
async def paginate_courses(page_size=20):
    courses = factory.courses
    last_id = last_title = None
    
    while True:
        items, next_id, next_title = await courses.find_paginated(
            filter={'status': 'published'},
            sort=[('title', 1)],
            limit=page_size,
            last_id=last_id,
            last_sort_value=last_title
        )
        if not items:
            break
            
        for course in items:
            print(f"  - {course['title']}")
            
        last_id, last_title = next_id, next_title
```

### Scheduled Cleanup Jobs
```python
async def run_database_cleanup():
    print(f"Starting cleanup at {datetime.now()}")
    
    expired = await factory.enrollments.expire_enrollments()
    notifs_cleaned = await factory.notifications.cleanup_expired()
    await factory.notifications.delete_read_notifications(older_than_days=30)
    await factory.recommendations.cleanup_expired()
    await factory.offline.cleanup_expired()
    await factory.progress.cleanup_old_data(days_to_keep=90)
    
    print(f"Cleanup completed at {datetime.now()}")
```

## Error Handling
```python
from repositories.errors import (
    RepositoryError, ConnectionError, DuplicateKeyError,
    NotFoundError, ValidationError, TransactionError
)

async def safe_user_operation(user_id):
    try:
        user = await factory.users.find_by_id(user_id)
        if not user:
            raise NotFoundError(f"User {user_id} not found")
        return user
    except NotFoundError as e:
        logger.warning(f"User not found: {e}")
        return None
    except DuplicateKeyError as e:
        logger.error(f"Duplicate key: {e}")
        raise
    except ConnectionError as e:
        logger.error(f"DB connection failed: {e}")
        await asyncio.sleep(1)
        return await safe_user_operation(user_id)  # Retry
    except RepositoryError as e:
        logger.error(f"Repository error: {e}")
        raise
```

## Best Practices

### 1. Always Use the Factory
```python
# ❌ Don't create repositories directly
users = UserRepository(db)

# ✅ Use the factory
factory = RepositoryFactory(db)
users = factory.users
```

### 2. Handle Specific Exceptions
```python
# ✅ Specific and actionable
try:
    user = await users.find_by_id(user_id)
except NotFoundError:
    return None
except ConnectionError:
    await asyncio.sleep(1)
    return await users.find_by_id(user_id)
```

### 3. Use Projections for Performance
```python
# ✅ Retrieves only needed fields
users = await users.find_many(
    {'role': 'student'},
    projection={'name.display': 1, 'email': 1}
)
```

### 4. Batch Operations for Multiple Items
```python
# ✅ Batch operation (fast)
await users.bulk_status_update(user_ids, 'suspended')
```

### 5. Use Transactions for Consistency
```python
# ✅ Atomic operation
async with factory.users.transaction():
    await enrollments.enroll_user(user_id, course_id)
    await courses.increment_enrollment_count(course_id)
```

## Performance Optimization
The repositories automatically create optimal indexes. Key indexes include:
| Collection | Index | Purpose |
| --- | --- | --- |
| users | `phoneNumber:1` | Fast login by phone |
| users | `email:1` | Optional email lookup |
| courses | `slug:1` | URL-friendly course lookup |
| courses | `status:1, stats.averageRating:-1` | Popular published courses |
| enrollments | `userId:1, courseId:1` | Unique enrollment constraint |
| enrollments | `userId:1, timestamps.lastAccessed:-1` | User's recent activity |
| progress_buckets | `metadata.userId:1, timestamp:-1` | User progress timeline |
| notifications | `userId:1, createdAt:-1` | User's notifications feed |

**Query Optimization Tips:**
- Use covered queries when possible
- Always specify `limit` for user-facing queries
- Use time-series collections for event data (`progress_buckets`, `ai_interactions_ts`)

## Testing

### Unit Testing with Async Mocks
```python
import pytest
import pytest_asyncio
from mongomock import MongoClient
from repositories.factories import init_repository_factory

@pytest_asyncio.fixture
async def factory():
    """Create a test factory with in-memory MongoDB."""
    client = MongoClient()
    db = client['test_db']
    return init_repository_factory(db)

@pytest.mark.asyncio
async def test_user_creation(factory):
    user_id = await factory.users.insert_one({
        'phoneNumber': '+1234567890',
        'passwordHash': 'hash123',
        'role': 'student',
        'status': 'active'
    })
    assert user_id is not None
    user = await factory.users.find_by_id(user_id)
    assert user['phoneNumber'] == '+1234567890'

@pytest.mark.asyncio
async def test_enrollment_progress(factory):
    user_id = await factory.users.insert_one({
        'phoneNumber': '+1111111111', 'passwordHash': 'hash', 'role': 'student'
    })
    course_id = await factory.courses.insert_one({
        'title': 'Test Course', 'slug': 'test', 'status': 'published',
        'stats': {'totalResources': 10}
    })
    
    enrollment_id = await factory.enrollments.enroll_user(user_id, course_id)
    result = await factory.enrollments.update_progress(enrollment_id, resource_id=ObjectId(), study_time_seconds=120)
    
    assert result['percentage'] == 10.0
    assert not result['is_completed']
```

## FAQ

**Q: How do I handle connection pooling?**  
The repository layer uses PyMongo's built-in connection pooling. Configure it when creating the async client:
```python
client = AsyncMongoClient(
    'mongodb://localhost:27017',
    maxPoolSize=100,
    minPoolSize=10,
    maxIdleTimeMS=10000
)
```

**Q: How do I implement soft deletes?**  
```python
await factory.users.soft_delete(user_id)
deleted = await factory.users.find_deleted_users()
await factory.users.restore(user_id)
```

**Q: How do I handle timeouts?**  
The repository includes automatic retries with exponential backoff. Configure via the `retry_on_connection_failure` decorator parameters.

**Q: Can I use this with async frameworks like FastAPI?**  
Yes! Native async support is built-in:
```python
from fastapi import FastAPI
from pymongo import AsyncMongoClient
from repositories.factories import init_repository_factory

app = FastAPI()

@app.on_event("startup")
async def startup():
    app.state.client = AsyncMongoClient('mongodb://localhost:27017')
    app.state.db = app.state.client['edulearn']
    app.state.factory = init_repository_factory(app.state.db)

@app.get("/users/{user_id}")
async def get_user(user_id: str):
    user = await app.state.factory.users.find_by_id(user_id)
    return user

@app.on_event("shutdown")
async def shutdown():
    app.state.client.close()
```

**Q: How do I monitor performance?**  
```python
import logging
logging.getLogger('repositories').setLevel(logging.DEBUG)
# Logs all database operations with timing
```

## API Reference

| Method | Description | Parameters |
| --- | --- | --- |
| `find_by_id(id)` | Find document by ID | `id`: ObjectId or string |
| `find_one(filter)` | Find one document | `filter`: MongoDB query |
| `find_many(filter, sort, limit, skip, projection)` | Find multiple documents | All standard MongoDB options |
| `insert_one(document)` | Insert single document | `document`: Dict to insert |
| `insert_many(documents)` | Insert multiple documents | `documents`: List of dicts |
| `update_one(filter, update, upsert)` | Update single document | Standard MongoDB update |
| `update_many(filter, update)` | Update multiple documents | Standard MongoDB update |
| `delete_one(filter)` | Delete single document | `filter`: MongoDB query |
| `delete_many(filter)` | Delete multiple documents | `filter`: MongoDB query |
| `count(filter)` | Count documents | `filter`: MongoDB query |
| `exists(filter)` | Check if documents exist | `filter`: MongoDB query |
| `aggregate(pipeline)` | Run aggregation | `pipeline`: Aggregation stages |
| `bulk_write(operations)` | Bulk write operations | `operations`: List of write ops |
| `distinct(field, filter)` | Get distinct values | `field`: Field name |


