# EduLearn MongoDB Repository Layer

A production-grade Python repository pattern implementation for MongoDB, designed for the EduLearn educational platform. This library provides a clean, type-safe, and maintainable way to interact with MongoDB collections following domain-driven design principles.

[![Python 3.8+](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/downloads/)
[![MongoDB](https://img.shields.io/badge/MongoDB-4.4+-green.svg)](https://www.mongodb.com/)
[![PyMongo](https://img.shields.io/badge/pymongo-4.0+-yellow.svg)](https://pymongo.readthedocs.io/)

## 📚 Table of Contents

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

- **Consistent patterns** for all database operations
- **Production-ready error handling** with detailed context
- **Type safety** with full Python type hints
- **Testability** through clean separation of concerns
- **Performance optimizations** built-in (connection pooling, retries, bulk operations)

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
│ ✓ Transaction support with context managers             │
│ ✓ Bulk operations with partial failure handling         │
│ ✓ Cursor-based pagination for scalable queries         │
│ ✓ Structured logging throughout                         │
│ ✓ Factory pattern for centralized management            │
└─────────────────────────────────────────────────────────┘
```

## Quick Start (5 Minutes)

### 1. Basic Setup

```python
from pymongo import MongoClient
from repositories.factories import init_repository_factory

# Connect to MongoDB
client = MongoClient('mongodb://localhost:27017')
db = client['edulearn']

# Initialize the repository factory (your one-stop shop for all repositories)
factory = init_repository_factory(db)
```

### 2. Your First Operations

```python
import asyncio
from datetime import datetime

async def quick_example():
    # Get repository instances
    users = factory.users
    courses = factory.courses
    enrollments = factory.enrollments
    
    # 1. Create a user
    user_id = await users.insert_one({
        'phoneNumber': '+1234567890',
        'passwordHash': 'hashed_123',
        'role': 'student',
        'name': {
            'first': 'Alex',
            'last': 'Johnson',
            'display': 'Alex Johnson'
        },
        "timestamps": {
            "created": datetime.now()
         },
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
        'classification': {
            'difficulty': 'beginner'
        },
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
    
    return user_id, course_id

# Run the example
asyncio.run(quick_example())
```

## Core Concepts

### The Repository Pattern

Each collection has its own repository class that inherits from a base `Repository` class. This provides:

- **Consistent API** across all collections
- **Encapsulation** of database logic
- **Testability** through dependency injection
- **Separation of concerns** between data access and business logic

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
# enrollments = EnrollmentRepository(db)

# Use the factory:
factory = RepositoryFactory(db)
users = factory.users
courses = factory.courses
enrollments = factory.enrollments

# The factory ensures each repository is created only once
# and properly configured with the same database connection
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

**Purpose**: Manage user accounts, authentication, devices, and sessions.

```python
# Get the repository
users = factory.users

# Find users by various criteria
user = await users.find_by_phone('+1234567890')
user = await users.find_by_email('alex@example.com')
user = await users.find_by_uuid('550e8400-e29b-41d4-a716-446655440000')

active_users = await users.find_by_status('active')
students = await users.find_by_role('student')
recent_users = await users.find_active_since(datetime(2024, 1, 1))

# Manage devices
await users.register_device(user_id, {
    'deviceId': 'iphone-13-pro',
    'type': 'mobile',
    'model': 'iPhone 13 Pro',
    'osVersion': '17.0',
    'appVersion': '2.1.0',
    'pushToken': 'expo-abc123'
})

await users.remove_device(user_id, 'iphone-13-pro')

# Track sessions
await users.add_session(user_id, {
    'token': 'jwt-token-here',
    'ipAddress': '192.168.1.100',
    'expiresAt': datetime.now() + timedelta(days=7)
})

# Update user activity
await users.update_last_login(user_id, '192.168.1.100', 'iphone-13-pro')

# Get user statistics
stats = await users.get_user_stats(user_id)
print(f"Login count: {stats['loginCount']}")
print(f"Active devices: {stats['activeDevices']}")
print(f"Account age: {stats['accountAge']} days")

# Soft delete and restore
await users.soft_delete(user_id)
await users.restore(user_id)

# Find inactive users (for re-engagement campaigns)
inactive = await users.find_inactive_users(inactive_days=90)
```

### 2. CourseRepository 📚

**Purpose**: Manage courses, modules, and content structure.

```python
courses = factory.courses

# Find courses
course = await courses.find_by_slug('python-beginners')
published = await courses.find_published(limit=10)
free_courses = await courses.find_free_courses()

# Search courses
results = await courses.search_courses(
    'python',
    filters={'classification.difficulty': 'beginner'}
)

# Get popular and top-rated
popular = await courses.find_popular_courses(limit=5)
top_rated = await courses.find_top_rated(min_ratings=10)

# Manage modules
module_number = await courses.add_module(course_id, {
    'title': 'Introduction to Python',
    'description': 'Your first steps in Python',
    'estimatedMinutes': 45,
    'isFreePreview': True
})

await courses.update_module(course_id, module_number, {
    'title': 'Updated Module Title'
})

# Add resources to modules
await courses.add_resource_to_module(
    course_id,
    module_number,
    {
        'title': 'Variables Video',
        'type': 'video',
        'isFreePreview': True,
        'sortOrder': 1
    },
    resource_id=ObjectId()
)

# Update course metrics
await courses.update_rating(course_id, 4.5)
await courses.increment_enrollment_count(course_id)

# Publish and archive
await courses.publish_course(course_id, published_by=user_id)
await courses.archive_course(course_id)

# Validate module structure
validation = await courses.validate_module_structure(course_id)
if not validation['valid']:
    print(f"Issues found: {validation['issues']}")
```

### 3. EnrollmentRepository 📝

**Purpose**: Track user enrollments, progress, and completion.

```python
enrollments = factory.enrollments

# Enroll a user
enrollment_id = await enrollments.enroll_user(
    user_id,
    course_id,
    purchase_data={
        'type': 'one_time',
        'amount': Decimal('49.99'),
        'currency': 'USD',
        'status': 'completed'
    }
)

# Find enrollments
user_enrollments = await enrollments.find_by_user(user_id)
course_enrollments = await enrollments.find_by_course(course_id)
active = await enrollments.find_active_enrollments(user_id)
completed = await enrollments.find_completed_enrollments(user_id)

# Track progress
progress = await enrollments.update_progress(
    enrollment_id,
    resource_id=video_resource_id,
    study_time_seconds=300  # 5 minutes
)

print(f"Progress: {progress['percentage']:.1f}%")
print(f"Completed {progress['completed_resources']} of {progress['total_resources']}")

# Mark as completed
await enrollments.mark_completed(enrollment_id)

# Generate certificate
await enrollments.generate_certificate(
    enrollment_id,
    certificate_url='https://storage.example.com/certificates/abc123.pdf'
)

# Get statistics
stats = await enrollments.get_user_enrollment_stats(user_id)
print(f"Completion rate: {stats['completion_rate']:.1f}%")
print(f"Total study time: {stats['total_study_time_hours']:.1f} hours")

# Find users at risk of dropping out
at_risk = await enrollments.get_users_at_risk(
    days_inactive=14,
    min_progress=30.0
)

for user in at_risk:
    print(f"User {user['user_name']} hasn't accessed {user['course_title']} in {user['days_inactive']} days")

# Batch operations
await enrollments.expire_enrollments()  # Mark expired as failed

count, ids = await enrollments.bulk_enroll(
    user_ids=[user_id1, user_id2, user_id3],
    course_id=course_id
)
print(f"Enrolled {count} users")
```

### 4. ProgressBucketRepository 📊

**Purpose**: Time-series tracking of granular progress events for analytics.

```python
progress = factory.progress

# Track individual events
await progress.track_progress(
    user_id=user_id,
    enrollment_id=enrollment_id,
    course_id=course_id,
    resource_id=resource_id,
    event_type='view',
    value=1.0,
    metadata={'position': 120, 'quality': '1080p'}
)

await progress.track_progress(
    user_id=user_id,
    enrollment_id=enrollment_id,
    course_id=course_id,
    resource_id=quiz_id,
    event_type='quiz_score',
    value=85.0,
    metadata={'questions_correct': 17, 'total_questions': 20}
)

# Batch track multiple events
await progress.track_batch_progress([
    {
        'user_id': user_id,
        'enrollment_id': enrollment_id,
        'course_id': course_id,
        'event_type': 'view',
        'value': 1.0
    },
    {
        'user_id': user_id,
        'enrollment_id': enrollment_id,
        'course_id': course_id,
        'event_type': 'interaction',
        'value': 1.0,
        'metadata': {'action': 'pause'}
    }
])

# Get user's progress over time
timeline = await progress.get_user_progress_over_time(
    user_id,
    course_id,
    start_time=datetime.now() - timedelta(days=7),
    end_time=datetime.now()
)

# Analyze course engagement
engagement = await progress.get_course_engagement(
    course_id,
    start_time=datetime.now() - timedelta(days=30),
    end_time=datetime.now(),
    bucket_size='day'  # 'hour', 'day', or 'week'
)

for day in engagement:
    print(f"{day['bucket']}: {day['unique_users']} active users, {day['total_events']} events")

# Get learning streak
streak = await progress.get_user_learning_streak(user_id)
print(f"Current streak: {streak['current_streak']} days")
print(f"Longest streak: {streak['longest_streak']} days")
print(f"Total active days: {streak['total_active_days']}")

# Get engagement heatmap (for GitHub-style calendar)
heatmap = await progress.get_engagement_heatmap(user_id, weeks=12)

# Clean up old data (run as a scheduled job)
deleted = await progress.cleanup_old_data(days_to_keep=90)
print(f"Cleaned up {deleted} old progress records")
```

### 5. AIInteractionRepository 🤖

**Purpose**: Track AI assistant conversations for analytics and improvement.

```python
ai = factory.ai

# Track an AI interaction
interaction_id = await ai.track_interaction(
    user_id=user_id,
    session_id='chat-session-123',
    query='How do I declare a variable in Python?',
    response='In Python, you declare variables by assignment: x = 5',
    model_used='gpt-4',
    tokens_used=45,
    response_time_ms=850,
    metadata={'context': 'python-beginners-course', 'lesson': 'variables'}
)

# Add user feedback
await ai.track_feedback(
    interaction_id,
    rating=5,
    feedback_text='Very helpful explanation!'
)

# Get conversation history
session_history = await ai.get_session_history('chat-session-123')
for message in session_history:
    print(f"User: {message['query']}")
    print(f"AI: {message['response'][:100]}...")

# Analyze model usage
usage = await ai.get_model_usage_stats(days=30)
for model in usage:
    print(f"{model['model']}: {model['total_interactions']} interactions, {model['total_tokens']} tokens")

# Get usage trends
trends = await ai.get_usage_trends(days=30, bucket_size='day')

# Find most common queries
top_queries = await ai.get_top_queries(limit=10)
for query in top_queries:
    print(f"'{query['_id']}' asked {query['count']} times")

# Analyze feedback
feedback = await ai.get_feedback_analytics()
print(f"Average rating: {feedback['avg_rating']:.1f}/5")
print(f"Rating breakdown: {feedback['rating_breakdown']}")

# Estimate costs
costs = await ai.estimate_token_costs(days=30)
print(f"Total tokens: {costs['total_tokens']:,}")
print(f"Estimated cost: ${costs['total_cost']:.2f}")
```

### 6. AchievementRepository 🏆

**Purpose**: Gamification - track user achievements and progress.

```python
achievements = factory.achievements

# Create a new achievement for a user
achievement_id = await achievements.create_achievement(
    user_id,
    {
        'type': 'course_completion',
        'name': 'Python Master',
        'description': 'Complete the Python for Beginners course',
        'tier': 'silver',
        'iconUrl': 'https://assets.example.com/badges/python-master.png'
    },
    target=10  # Complete 10 modules
)

# Track progress (e.g., when user completes a module)
result = await achievements.track_progress(
    user_id,
    achievement_type='course_completion',
    increment=1,
    metadata={'course_id': course_id}
)

if result['earned_count'] > 0:
    for r in result['results']:
        if r.get('earned'):
            print(f"🏆 Achievement unlocked: {r['achievement']['name']}")

# Find user's achievements
earned = await achievements.find_by_user(user_id)
in_progress = await achievements.find_in_progress(user_id)
recent = await achievements.find_recent_earned(user_id, limit=5)

# Get user stats
stats = await achievements.get_user_stats(user_id)
print(f"Total earned: {stats['total_earned']}")
print(f"In progress: {stats['total_in_progress']}")
print("Breakdown by tier:")
for tier, counts in stats['tier_breakdown'].items():
    print(f"  {tier}: {counts['earned']}/{counts['total']}")

# Get leaderboard
leaderboard = await achievements.get_leaderboard(limit=10)
for i, user in enumerate(leaderboard, 1):
    print(f"{i}. {user['user_name']}: {user['achievement_count']} achievements")

# Global statistics
global_stats = await achievements.get_achievement_stats(days=30)
print(f"Global achievements earned (30 days): {global_stats['total_earned']}")
print(f"Unique users: {global_stats['unique_users']}")
```

### 7. RecommendationRepository 🎯

**Purpose**: Personalized course recommendations.

```python
recs = factory.recommendations

# Save recommendations for a user
await recs.save_recommendations(
    user_id,
    [
        {
            'courseId': course_id_1,
            'type': 'collaborative',
            'score': 0.95,
            'reason': 'Users similar to you loved this course',
            'explanation': 'Based on your interest in Python'
        },
        {
            'courseId': course_id_2,
            'type': 'content_based',
            'score': 0.82,
            'reason': 'Matches your learning history',
            'explanation': 'You completed similar courses'
        }
    ],
    ttl_days=7  # Recommendations expire after 7 days
)

# Get current recommendations for a user
recommendations = await recs.get_for_user(user_id, limit=5)
if recommendations:
    for rec in recommendations['recommendations']:
        print(f"Course ID: {rec['courseId']}, Score: {rec['score']:.2f}")

# Get top recommendations with course details
top_recs = await recs.get_top_recommendations(
    user_id,
    limit=5,
    exclude_enrolled=True
)

for rec in top_recs:
    print(f"📚 {rec['course']['title']}")
    print(f"   Score: {rec['score']:.2f}")
    print(f"   Why: {rec['reason']}")

# Record that user clicked on a recommendation
if top_recs:
    await recs.record_click(user_id, top_recs[0]['courseId'])

# Get recommendation effectiveness metrics
effectiveness = await recs.get_recommendation_effectiveness(days=30)
print(f"Overall CTR: {effectiveness['overall_ctr']:.1f}%")
for rec_type in effectiveness['by_type']:
    print(f"{rec_type['type']}: {rec_type['click_through_rate']:.1f}% CTR")

# Clean up expired recommendations (run as scheduled job)
deleted = await recs.cleanup_expired()
```

### 8. NotificationRepository 🔔

**Purpose**: Manage user notifications across platforms.

```python
notifications = factory.notifications

# Create a single notification
notif_id = await notifications.create_notification(
    user_id=user_id,
    notification_type='course_update',
    title='New Content Available!',
    body='Module 3: Advanced Python has been added to your course',
    data={'course_id': course_id, 'module': 3},
    expires_in_days=30
)

# Create bulk notifications (e.g., for announcements)
notif_ids = await notifications.create_bulk(
    user_ids=[user_id1, user_id2, user_id3],
    notification_type='system_alert',
    title='Scheduled Maintenance',
    body='Platform will be down for 1 hour on Sunday',
    expires_in_days=7
)

# Find user's notifications
unread = await notifications.find_by_user(user_id, include_read=False)
all_notifs = await notifications.find_by_user(user_id, include_read=True, limit=20)

# Get unread count
unread_count = await notifications.find_unread_count(user_id)
print(f"You have {unread_count} unread notifications")

# Mark as read
await notifications.mark_as_read(notif_id)
await notifications.mark_all_as_read(user_id)  # Mark all as read

# Find unsent notifications (for background processing)
unsent = await notifications.find_unsent()
for notif in unsent:
    # Send via push/email
    await send_notification(notif)
    await notifications.mark_as_sent(notif['_id'])

# Get notification analytics
stats = await notifications.get_notification_stats(user_id, days=30)
print(f"Total notifications: {stats['total_notifications']}")
print(f"Read rate: {stats['overall_read_rate']:.1f}%")
for notif_type in stats['by_type']:
    print(f"  {notif_type['type']}: {notif_type['read_rate']:.1f}% read")

# Clean up old notifications (run as scheduled job)
deleted = await notifications.delete_read_notifications(older_than_days=30)
deleted += await notifications.cleanup_expired()
print(f"Cleaned up {deleted} old notifications")
```

### 9. OfflineContentRepository 📱

**Purpose**: Track content downloaded for offline access.

```python
offline = factory.offline

# Track a new download
download_id = await offline.track_download(
    user_id=user_id,
    resource_id=video_resource_id,
    device_info={
        'deviceId': 'iphone-13-pro',
        'type': 'mobile',
        'model': 'iPhone 13 Pro'
    },
    file_info={
        'path': '/storage/emulated/0/edulearn/video_123.mp4',
        'size': 250_000_000,  # 250 MB
        'checksum': 'sha256-hash-here'
    },
    expires_in_days=30
)

# Find user's downloads
user_downloads = await offline.find_by_user(user_id)
device_downloads = await offline.find_by_device('iphone-13-pro')

# Check if a specific resource is downloaded
download = await offline.find_by_user_and_resource(
    user_id,
    video_resource_id,
    device_id='iphone-13-pro'
)

if download:
    print(f"Resource downloaded on {download['timestamps']['downloaded']}")

# Update status (e.g., when download fails)
await offline.update_status(download_id, 'failed')
await offline.mark_as_failed(download_id, 'Network timeout')

# Track when offline content is accessed
await offline.update_last_accessed(download_id)

# Extend expiry (e.g., when user watches offline content)
await offline.refresh_expiry(download_id, additional_days=30)

# Find expiring/downloads
expiring = await offline.find_expiring_soon(days_threshold=3)
for dl in expiring:
    print(f"Download for user {dl['userId']} expires on {dl['timestamps']['expires']}")

# Remove a download
await offline.remove_download(user_id, video_resource_id, 'iphone-13-pro')

# Get user statistics
stats = await offline.get_user_stats(user_id)
print(f"Total downloads: {stats['total_items']}")
print(f"Storage used: {stats['total_size_bytes'] / 1_000_000:.1f} MB")
print(f"By device:")
for device in stats['by_device']:
    print(f"  {device['_id']}: {device['count']} items, {device['total_size'] / 1_000_000:.1f} MB")

# Get resource download stats
resource_stats = await offline.get_resource_download_stats(video_resource_id)
print(f"Resource downloaded {resource_stats['total_downloads']} times by {resource_stats['unique_users']} users")

# Clean up expired downloads (run as scheduled job)
deleted = await offline.cleanup_expired()
print(f"Removed {deleted} expired download records")
```

## Advanced Usage

### Transactions

For operations that need to be atomic across multiple collections:

```python
async def purchase_course(user_id: ObjectId, course_id: ObjectId, payment_id: str):
    """Atomic course purchase with enrollment creation and payment tracking."""
    
    # Start a transaction
    with factory.users.transaction() as session:
        try:
            # 1. Create enrollment (using the session)
            enrollment_id = await factory.enrollments.enroll_user(
                user_id, 
                course_id,
                purchase_data={
                    'type': 'one_time',
                    'status': 'pending',
                    'purchaseId': ObjectId(payment_id)
                },
                session=session
            )
            
            # 2. Update course enrollment count
            await factory.courses.increment_enrollment_count(course_id, session=session)
            
            # 3. Create notification
            await factory.notifications.create_notification(
                user_id,
                'purchase_confirmation',
                'Purchase Successful!',
                f'You are now enrolled in the course',
                data={'course_id': course_id, 'enrollment_id': enrollment_id},
                session=session
            )
            
            # All operations succeeded, transaction will auto-commit
            return enrollment_id
            
        except Exception as e:
            # Transaction will automatically abort
            print(f"Purchase failed: {e}")
            raise
```

### Bulk Operations with Error Handling

```python
# Bulk update with partial failure handling
try:
    result = await factory.users.bulk_write([
        pymongo.UpdateOne(
            {'_id': user_id1},
            {'$set': {'status': 'suspended'}}
        ),
        pymongo.UpdateOne(
            {'_id': user_id2},
            {'$set': {'status': 'suspended'}}
        ),
        pymongo.UpdateOne(
            {'_id': invalid_id},  # This might fail
            {'$set': {'status': 'suspended'}}
        )
    ], ordered=False)
    
    print(f"Bulk write completed:")
    print(f"  Modified: {result.modified_count}")
    print(f"  Matched: {result.matched_count}")
    
except BulkOperationError as e:
    print(f"Bulk operation partially failed:")
    print(f"  Successful: {e.successful}")
    print(f"  Failed: {e.failed}")
    for error in e.errors[:3]:  # Show first few errors
        print(f"  Error: {error}")
```

### Cursor-Based Pagination

For efficient pagination of large result sets:

```python
async def paginate_courses(page_size=20):
    """Paginate through all published courses."""
    
    courses = factory.courses
    last_id = None
    last_title = None
    page_num = 1
    
    while True:
        # Get next page
        items, next_id, next_title = await courses.find_paginated(
            filter={'status': 'published'},
            sort=[('title', 1)],  # Sort by title ascending
            limit=page_size,
            last_id=last_id,
            last_sort_value=last_title
        )
        
        if not items:
            break  # No more items
        
        print(f"Page {page_num}: {len(items)} courses")
        for course in items:
            print(f"  - {course['title']}")
        
        # Prepare for next page
        last_id = next_id
        last_title = next_title
        page_num += 1
        
        if not next_id:
            break  # Last page
```

### Soft Delete Pattern

```python
# Soft delete a user
await factory.users.soft_delete(user_id)

# Later, find and possibly restore
deleted_users = await factory.users.find_deleted_users()
for user in deleted_users:
    if should_restore(user):
        await factory.users.restore(user['_id'])
        print(f"Restored user: {user['name']['display']}")
```

### Scheduled Cleanup Jobs

```python
async def run_database_cleanup():
    """Run all cleanup tasks (call this daily via cron)."""
    
    print(f"Starting cleanup at {datetime.now()}")
    
    # Clean up expired data
    expired_enrollments = await factory.enrollments.expire_enrollments()
    print(f"Expired {expired_enrollments} enrollments")
    
    deleted_notifications = await factory.notifications.cleanup_expired()
    deleted_notifications += await factory.notifications.delete_read_notifications(older_than_days=30)
    print(f"Cleaned up {deleted_notifications} notifications")
    
    deleted_recommendations = await factory.recommendations.cleanup_expired()
    print(f"Cleaned up {deleted_recommendations} recommendation sets")
    
    deleted_offline = await factory.offline.cleanup_expired()
    print(f"Cleaned up {deleted_offline} offline content records")
    
    deleted_progress = await factory.progress.cleanup_old_data(days_to_keep=90)
    print(f"Cleaned up {deleted_progress} old progress records")
    
    print(f"Cleanup completed at {datetime.now()}")
```

## Error Handling

### Complete Error Handling Example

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
        # Handle not found - this is expected sometimes
        logger.warning(f"User not found: {e}")
        return None
        
    except DuplicateKeyError as e:
        # Handle duplicate - this indicates a logic error
        logger.error(f"Duplicate key violation: {e}")
        # Maybe try to recover or notify admin
        raise
        
    except ValidationError as e:
        # Handle validation - client error
        logger.error(f"Validation failed: {e}")
        # Return 400 to client
        raise
        
    except ConnectionError as e:
        # Handle connection issues - might be temporary
        logger.error(f"Database connection failed: {e}")
        # Implement retry logic or circuit breaker
        await asyncio.sleep(1)
        return await safe_user_operation(user_id)  # Retry
        
    except TransactionError as e:
        # Handle transaction failures
        logger.error(f"Transaction failed: {e}")
        # May need to roll back business logic
        raise
        
    except RepositoryError as e:
        # Catch-all for other repository errors
        logger.error(f"Repository error: {e}")
        raise
```

## Best Practices

### 1. Always Use the Factory

```python
# ❌ Don't create repositories directly
users = UserRepository(db)
courses = CourseRepository(db)
# This can lead to inconsistent connections and duplicate instances

# ✅ Use the factory
factory = RepositoryFactory(db)
users = factory.users
courses = factory.courses
# Factory ensures singletons and consistent configuration
```

### 2. Handle Specific Exceptions

```python
# ❌ Too broad
try:
    await users.find_by_id(user_id)
except Exception as e:
    print(f"Error: {e}")

# ✅ Specific and actionable
try:
    user = await users.find_by_id(user_id)
except NotFoundError:
    # This is expected, handle gracefully
    return None
except ConnectionError:
    # Temporary issue, can retry
    await asyncio.sleep(1)
    return await users.find_by_id(user_id)
except DuplicateKeyError:
    # Logic error that needs fixing
    logger.error("Duplicate key - check unique constraints")
    raise
```

### 3. Use Projections for Performance

```python
# ❌ Retrieves entire document
users = await users.find_many({'role': 'student'})

# ✅ Retrieves only needed fields
users = await users.find_many(
    {'role': 'student'},
    projection={
        'name.display': 1,
        'email': 1,
        'profile.imageUrl': 1
    }
)
```

### 4. Batch Operations for Multiple Items

```python
# ❌ Individual operations (slow)
for user_id in user_ids:
    await users.update_status(user_id, 'suspended')

# ✅ Batch operation (fast)
await users.bulk_status_update(user_ids, 'suspended')
```

### 5. Use Transactions for Consistency

```python
# ❌ Inconsistent if second operation fails
await enrollments.enroll_user(user_id, course_id)
await courses.increment_enrollment_count(course_id)  # Could fail

# ✅ Atomic operation
async with factory.users.transaction():
    await enrollments.enroll_user(user_id, course_id)
    await courses.increment_enrollment_count(course_id)
```

### 6. Monitor Connection Retries

```python
# Configure logging to monitor connection issues
import logging
logging.getLogger('repositories.base').setLevel(logging.INFO)

# You'll see logs like:
# "Connection failure in find_by_id, retrying in 0.20s (attempt 1/3)"
```

## Performance Optimization

### Index Strategy

The repositories automatically create optimal indexes. Key indexes include:

| Collection | Index | Purpose |
|------------|-------|---------|
| users | `phoneNumber:1` | Fast login by phone |
| users | `email:1` | Optional email lookup |
| courses | `slug:1` | URL-friendly course lookup |
| courses | `status:1, stats.averageRating:-1` | Popular published courses |
| enrollments | `userId:1, courseId:1` | Unique enrollment constraint |
| enrollments | `userId:1, timestamps.lastAccessed:-1` | User's recent activity |
| progress_buckets | `metadata.userId:1, timestamp:-1` | User progress timeline |
| notifications | `userId:1, createdAt:-1` | User's notifications feed |

### Query Optimization Tips

1. **Use covered queries** when possible:
```python
# This query can be satisfied entirely from the index
await users.find_many(
    {'role': 'student'},
    projection={'_id': 1}  # Only need IDs
)
```

2. **Limit result sets**:
```python
# Always specify limit for user-facing queries
recent = await notifications.find_by_user(user_id, limit=20)
```

3. **Use time-series collections** for event data:
```python
# progress_buckets and ai_interactions_ts are optimized for time-based queries
trends = await progress.get_course_engagement(course_id, start, end)
```

## Testing

### Unit Testing with Mock Database

```python
import pytest
from mongomock import MongoClient
from repositories.factories import init_repository_factory

@pytest.fixture
async def factory():
    """Create a test factory with in-memory MongoDB."""
    client = MongoClient()
    db = client['test_db']
    return init_repository_factory(db)

@pytest.mark.asyncio
async def test_user_creation(factory):
    """Test creating a user."""
    user_id = await factory.users.insert_one({
        'phoneNumber': '+1234567890',
        'passwordHash': 'hash123',
        'role': 'student',
        'status': 'active'
    })
    
    assert user_id is not None
    
    # Verify we can find the user
    user = await factory.users.find_by_id(user_id)
    assert user['phoneNumber'] == '+1234567890'

@pytest.mark.asyncio
async def test_duplicate_phone(factory):
    """Test duplicate phone number handling."""
    user_data = {
        'phoneNumber': '+1234567890',
        'passwordHash': 'hash123',
        'role': 'student'
    }
    
    await factory.users.insert_one(user_data)
    
    with pytest.raises(DuplicateKeyError):
        await factory.users.insert_one(user_data)

@pytest.mark.asyncio
async def test_enrollment_progress(factory):
    """Test enrollment progress tracking."""
    # Create test data
    user_id = await factory.users.insert_one({
        'phoneNumber': '+1111111111',
        'passwordHash': 'hash',
        'role': 'student'
    })
    
    course_id = await factory.courses.insert_one({
        'title': 'Test Course',
        'slug': 'test-course',
        'status': 'published',
        'stats': {'totalResources': 10}
    })
    
    # Enroll user
    enrollment_id = await factory.enrollments.enroll_user(user_id, course_id)
    
    # Update progress
    result = await factory.enrollments.update_progress(
        enrollment_id,
        resource_id=ObjectId(),
        study_time_seconds=120
    )
    
    assert result['percentage'] == 10.0  # 1 of 10 resources
    assert not result['is_completed']
```

### Integration Testing with Real Database

```python
@pytest.mark.integration
@pytest.mark.asyncio
async def test_real_database_operations():
    """Test with real MongoDB (requires running instance)."""
    from pymongo import MongoClient
    
    # Connect to test database
    client = MongoClient('mongodb://localhost:27017')
    db = client['edulearn_test']
    factory = init_repository_factory(db)
    
    try:
        # Clean up before test
        await db.users.delete_many({})
        
        # Run tests
        user_id = await factory.users.insert_one({
            'phoneNumber': '+1234567890',
            'passwordHash': 'hash',
            'role': 'student'
        })
        
        user = await factory.users.find_by_id(user_id)
        assert user is not None
        
    finally:
        # Clean up
        await db.users.delete_many({})
        client.close()
```

## FAQ

### Q: How do I handle connection pooling?

The repository layer uses PyMongo's built-in connection pooling. Configure it when creating the client:

```python
client = MongoClient(
    'mongodb://localhost:27017',
    maxPoolSize=100,  # Maximum connections in pool
    minPoolSize=10,   # Minimum connections to maintain
    maxIdleTimeMS=10000  # Close idle connections after 10 seconds
)
```

### Q: How do I implement soft deletes?

Use the built-in soft delete methods:

```python
# Soft delete
await factory.users.soft_delete(user_id)

# Find deleted
deleted = await factory.users.find_deleted_users()

# Restore
await factory.users.restore(user_id)
```

### Q: How do I handle timeouts?

The repository includes automatic retries with exponential backoff. Configure retry settings:

```python
# In your code, retry decorator parameters can be adjusted
@retry_on_connection_failure(max_retries=5, base_delay=0.5)
async def my_critical_operation():
    # ...
```

### Q: Can I use this with async frameworks like FastAPI?

Yes! The repositories are async-ready:

```python
from fastapi import FastAPI, Depends
from repositories.factories import get_repository_factory

app = FastAPI()

@app.on_event("startup")
async def startup():
    client = MongoClient('mongodb://localhost:27017')
    db = client['edulearn']
    app.state.factory = init_repository_factory(db)

@app.get("/users/{user_id}")
async def get_user(user_id: str):
    factory = app.state.factory
    user = await factory.users.find_by_id(user_id)
    return user
```

### Q: How do I monitor performance?

Enable detailed logging:

```python
import logging

# Set repository logging to DEBUG for detailed operation logs
logging.getLogger('repositories').setLevel(logging.DEBUG)

# This will log all database operations with timing
```

### Q: How do I handle schema validation errors?

The repositories will raise `ValidationError` with details:

```python
try:
    await factory.users.insert_one(invalid_document)
except ValidationError as e:
    print(f"Validation failed: {e.details}")
    # e.details contains the validation error from MongoDB
```

## API Reference

### BaseRepository Methods

| Method | Description | Parameters |
|--------|-------------|------------|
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
