// Switch to EduLearn database
db = db.getSiblingDB("edulearn");

// ============================================
// Create collections with validation
// ============================================

print("Creating users collection...");
db.createCollection("users", {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["phoneNumber", "passwordHash", "role", "timestamps"],
      properties: {
        _id: { bsonType: "objectId" },
        uuid: { bsonType: "string", pattern: "^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$" },
        phoneNumber: { bsonType: "string", pattern: "^\\+[1-9]\\d{1,14}$" },
        phoneCountryCode: { bsonType: "string" },
        phoneVerified: { bsonType: "bool" },
        email: { bsonType: "string", pattern: "^.+@.+$" },
        passwordHash: { bsonType: "string" },
        name: {
          bsonType: "object",
          properties: {
            first: { bsonType: "string" },
            last: { bsonType: "string" },
            display: { bsonType: "string" }
          }
        },
        profile: {
          bsonType: "object",
          properties: {
            imageUrl: { bsonType: "string" },
            preferredLanguage: { bsonType: "string" },
            timezone: { bsonType: "string" },
            profileCompleted: { bsonType: "bool" }
          }
        },
        role: { enum: ["student", "admin", "content_manager", "moderator"] },
        status: { enum: ["active", "inactive", "suspended", "pending_verification"] },
        consents: {
          bsonType: "object",
          properties: {
            marketing: { bsonType: "bool" },
            dataProcessing: { bsonType: "bool" },
            grantedAt: { bsonType: "date" }
          }
        },
        activeDevices: {
          bsonType: "array",
          maxItems: 5,
          items: {
            bsonType: "object",
            required: ["deviceId", "lastActive"],
            properties: {
              deviceId: { bsonType: "string" },
              type: { bsonType: "string" },
              model: { bsonType: "string" },
              osVersion: { bsonType: "string" },
              appVersion: { bsonType: "string" },
              pushToken: { bsonType: "string" },
              fcmToken: { bsonType: "string" },
              lastActive: { bsonType: "date" },
              isActive: { bsonType: "bool" }
            }
          }
        },
        recentSessions: {
          bsonType: "array",
          maxItems: 10,
          items: {
            bsonType: "object",
            required: ["token", "startedAt"],
            properties: {
              token: { bsonType: "string" },
              deviceId: { bsonType: "string" },
              ipAddress: { bsonType: "string" },
              startedAt: { bsonType: "date" },
              lastActivity: { bsonType: "date" },
              expiresAt: { bsonType: "date" }
            }
          }
        },
        loginStats: {
          bsonType: "object",
          properties: {
            count: { bsonType: "int" },
            lastLogin: { bsonType: "date" },
            lastIp: { bsonType: "string" }
          }
        },
          timestamps: {
            bsonType: "object",
            required: ["created"],
            properties: {
              created: { bsonType: "date" },
              updated: { bsonType: "date" },
              deleted: { bsonType: "date" }
            }
          }
      }
    }
  }
});

print("Creating verification_codes collection...");
db.createCollection("verification_codes", {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["userId", "code", "type", "target", "expiresAt"],
      properties: {
        _id: { bsonType: "objectId" },
        userId: { bsonType: "objectId" },
        code: { 
          bsonType: "string", 
          description: "The verification OTP or hashed token." 
        },
        type: { 
          enum: ["phone_verification", "email_verification", "password_reset", "2fa"],
          description: "Matches your VerificationType enum."
        },
        target: { 
          bsonType: "string", 
          description: "The specific phone number or email address being verified." 
        },
        attempts: { 
          bsonType: "int", 
          minimum: 0,
          description: "Track failed attempts to prevent brute force."
        },
        verified: { 
          bsonType: "bool",
          description: "Flag to indicate if this specific code has been successfully used."
        },
        createdAt: { 
          bsonType: "date",
          description: "Mapped from your default_factory=datetime.now."
        },
        expiresAt: { 
          bsonType: "date",
          description: "The point in time when this code becomes invalid."
        }
      }
    }
  }
});


print("Creating courses collection...");
db.createCollection("courses", {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["title", "slug", "status"],
      properties: {
        _id: { bsonType: "objectId" },
        uuid: { bsonType: "string" },
        title: { bsonType: "string" },
        subtitle: { bsonType: "string" },
        slug: { bsonType: "string" },
        description: { bsonType: "object" },
        media: {
          bsonType: "object",
          properties: {
            coverImage: { bsonType: "string" },
            previewVideo: { bsonType: "string" }
          }
        },
        classification: {
          bsonType: "object",
          properties: {
            educationLevel: { enum: ["high_school", "college", "graduate", "professional"] },
            examType: { enum: ["TOEFL", "IGCSE", "SAT", "ACT", "GRE", "GMAT", "IELTS", "CUSTOM"] },
            difficulty: { enum: ["beginner", "intermediate", "advanced", "expert"] },
            categories: { bsonType: "array", items: { bsonType: "objectId" } }
          }
        },
        pricing: {
          bsonType: "object",
          properties: {
            basePrice: { bsonType: "decimal" },
            discountedPrice: { bsonType: "decimal" },
            currency: { bsonType: "string" },
            isFree: { bsonType: "bool" }
          }
        },
        stats: {
          bsonType: "object",
          properties: {
            estimatedHours: { bsonType: "int" },
            totalModules: { bsonType: "int" },
            totalResources: { bsonType: "int" },
            totalQuizzes: { bsonType: "int" },
            averageRating: { bsonType: "double" },
            totalRatings: { bsonType: "int" },
            totalEnrollments: { bsonType: "int" },
            completionRate: { bsonType: "double" }
          }
        },
        modules: {
          bsonType: "array",
          items: {
            bsonType: "object",
            required: ["title", "number"],
            properties: {
              title: { bsonType: "string" },
              description: { bsonType: "string" },
              number: { bsonType: "int" },
              estimatedMinutes: { bsonType: "int" },
              isFreePreview: { bsonType: "bool" },
              resources: {
                bsonType: "array",
                items: {
                  bsonType: "object",
                  required: ["resourceId", "type"],
                  properties: {
                    resourceId: { bsonType: "objectId" },
                    title: { bsonType: "string" },
                    type: { enum: ["video", "pdf", "quiz", "exercise", "interactive", "audio", "document"] },
                    isFreePreview: { bsonType: "bool" },
                    sortOrder: { bsonType: "int" }
                  }
                }
              }
            }
          }
        },
        status: { enum: ["draft", "pending_review", "published", "archived", "deprecated"] },
        version: { bsonType: "string" },
        audit: {
          bsonType: "object",
          required: ["createdAt"],
          properties: {
            createdBy: { bsonType: "objectId" },
            createdAt: { bsonType: "date" },
            updatedAt: { bsonType: "date" },
            publishedAt: { bsonType: "date" },
            lastReviewedAt: { bsonType: "date" }
          }
        }
      }
    }
  }
});

print("Creating resources collection...");
db.createCollection("resources", {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["resourceType", "status", "version"],
      properties: {
        _id: { bsonType: "objectId" },
        uuid: { bsonType: "string" },
        resourceType: { enum: ["video", "pdf", "quiz", "exercise", "interactive", "audio", "document"] },
        baseMetadata: {
          bsonType: "object",
          required: ["title"],
          properties: {
            title: { bsonType: "string" },
            description: { bsonType: "string" },
            thumbnailUrl: { bsonType: "string" },
            tags: { bsonType: "array", items: { bsonType: "string" } }
          }
        },
        content: {
          bsonType: "object",
          properties: {
            url: { bsonType: "string" },
            mimeType: { bsonType: "string" },
            fileSize: { bsonType: "long" },
            duration: { bsonType: "int" },
            pageCount: { bsonType: "int" },
            isDownloadable: { bsonType: "bool" }
          }
        },
        quizData: {
          bsonType: "object",
          description: "Present only when resourceType = 'quiz'",
          properties: {
            timeLimit: { bsonType: "int" },
            passingScore: { bsonType: "int" },
            maxAttempts: { bsonType: "int" },
            shuffleQuestions: { bsonType: "bool" },
            showAnswers: { bsonType: "bool" },
            difficulty: { enum: ["beginner", "intermediate", "advanced", "expert"] },
            questions: {
              bsonType: "array",
              items: {
                bsonType: "object",
                required: ["questionId", "text", "type"],
                properties: {
                  questionId: { bsonType: "objectId" },
                  text: { bsonType: "string" },
                  type: { enum: ["multiple_choice", "true_false", "short_answer", "essay", "fill_blank", "matching"] },
                  points: { bsonType: "int" },
                  explanation: { bsonType: "string" },
                  hint: { bsonType: "string" },
                  mediaUrl: { bsonType: "string" },
                  options: {
                    bsonType: "array",
                    items: {
                      bsonType: "object",
                      required: ["text", "isCorrect"],
                      properties: {
                        text: { bsonType: "string" },
                        isCorrect: { bsonType: "bool" },
                        explanation: { bsonType: "string" }
                      }
                    }
                  }
                }
              }
            }
          }
        },
        status: { enum: ["draft", "pending_review", "published", "archived"] },
        version: { bsonType: "string" },
        audit: {
          bsonType: "object",
          required: ["createdAt"],
          properties: {
            createdAt: { bsonType: "date" },
            updatedAt: { bsonType: "date" }
          }
        }
      }
    }
  }
});

print("Creating enrollments collection...");
db.createCollection("enrollments", {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["userId", "courseId"],
      properties: {
        _id: { bsonType: "objectId" },
        userId: { bsonType: "objectId" },
        courseId: { bsonType: "objectId" },
        purchase: {
          bsonType: "object",
          properties: {
            purchaseId: { bsonType: "objectId" },
            type: { enum: ["one_time", "subscription", "rental"] },
            amount: { bsonType: "decimal" },
            currency: { bsonType: "string" },
            status: { enum: ["pending", "completed", "failed", "refunded"] },
            expiresAt: { bsonType: "date" }
          }
        },
        progress: {
          bsonType: "object",
          properties: {
            percentage: { bsonType: "double" },
            completedResources: { bsonType: "array", items: { bsonType: "objectId" } },
            lastAccessed: { bsonType: "date" },
            totalStudyTime: { bsonType: "long" },
            isCompleted: { bsonType: "bool" },
            completedAt: { bsonType: "date" }
          }
        },
        certificate: {
          bsonType: "object",
          properties: {
            generated: { bsonType: "bool" },
            url: { bsonType: "string" }
          }
        },
        notes: { bsonType: "string" },
        timestamps: {
          bsonType: "object",
          required: ["enrolled"],
          properties: {
            enrolled: { bsonType: "date" },
            lastAccessed: { bsonType: "date" },
            completed: { bsonType: "date" }
          }
        }
      }
    }
  }
});

print("Creating user_achievements collection...");
db.createCollection("user_achievements", {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["userId", "earnedAt"],
      properties: {
        _id: { bsonType: "objectId" },
        userId: { bsonType: "objectId" },
        achievement: {
          bsonType: "object",
          required: ["type", "name"],
          properties: {
            type: { bsonType: "string" },
            name: { bsonType: "string" },
            description: { bsonType: "string" },
            iconUrl: { bsonType: "string" },
            tier: { enum: ["bronze", "silver", "gold", "platinum"] }
          }
        },
        progress: {
          bsonType: "object",
          properties: {
            current: { bsonType: "int" },
            target: { bsonType: "int" },
            percentComplete: { bsonType: "double" }
          }
        },
        earnedAt: { bsonType: "date" },
        metadata: { bsonType: "object" }
      }
    }
  }
});

print("Creating recommendations collection...");
db.createCollection("recommendations", {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["userId", "recommendations", "generatedAt"],
      properties: {
        _id: { bsonType: "objectId" },
        userId: { bsonType: "objectId" },
        recommendations: {
          bsonType: "array",
          items: {
            bsonType: "object",
            required: ["courseId", "score"],
            properties: {
              courseId: { bsonType: "objectId" },
              type: { bsonType: "string" },
              score: { bsonType: "double" },
              reason: { bsonType: "string" },
              explanation: { bsonType: "string" },
              expiresAt: { bsonType: "date" }
            }
          }
        },
        generatedAt: { bsonType: "date" },
        expiresAt: { bsonType: "date" }
      }
    }
  }
});

print("Creating notifications collection...");
db.createCollection("notifications", {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["userId", "type", "title", "body", "createdAt"],
      properties: {
        _id: { bsonType: "objectId" },
        userId: { bsonType: "objectId" },
        type: { enum: ["course_update", "achievement_unlocked", "recommendation", "purchase_confirmation", "system_alert", "reminder"] },
        title: { bsonType: "string" },
        body: { bsonType: "string" },
        data: { bsonType: "object" },
        status: {
          bsonType: "object",
          properties: {
            read: { bsonType: "bool" },
            readAt: { bsonType: "date" },
            sent: { bsonType: "bool" },
            sentAt: { bsonType: "date" }
          }
        },
        createdAt: { bsonType: "date" },
        expiresAt: { bsonType: "date" }
      }
    }
  }
});

print("Creating offline_content collection...");
db.createCollection("offline_content", {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["userId", "resourceId", "status", "downloadedAt"],
      properties: {
        _id: { bsonType: "objectId" },
        userId: { bsonType: "objectId" },
        resourceId: { bsonType: "objectId" },
        deviceInfo: {
          bsonType: "object",
          required: ["deviceId"],
          properties: {
            deviceId: { bsonType: "string" },
            type: { bsonType: "string" },
            model: { bsonType: "string" }
          }
        },
        file: {
          bsonType: "object",
          properties: {
            path: { bsonType: "string" },
            size: { bsonType: "long" },
            checksum: { bsonType: "string" }
          }
        },
        status: { enum: ["pending", "completed", "failed", "expired"] },
        timestamps: {
          bsonType: "object",
          required: ["downloaded"],
          properties: {
            downloaded: { bsonType: "date" },
            lastAccessed: { bsonType: "date" },
            expires: { bsonType: "date" }
          }
        }
      }
    }
  }
});

// ============================================
// Create Time-Series Collections (without validators)
// ============================================

print("Creating progress_buckets time-series collection...");
db.createCollection("progress_buckets", {
  timeseries: {
    timeField: "timestamp",
    metaField: "metadata",
    granularity: "minutes"
  }
});

print("Creating ai_interactions_ts time-series collection...");
db.createCollection("ai_interactions_ts", {
  timeseries: {
    timeField: "timestamp",
    metaField: "metadata",
    granularity: "hours"
  }
});

// ============================================
// Create Indexes
// ============================================

print("Creating indexes for users...");
db.users.createIndex({ phoneNumber: 1 }, { unique: true });
db.users.createIndex({ email: 1 }, { sparse: true });
db.users.createIndex({ uuid: 1 }, { unique: true });
db.users.createIndex({ status: 1, "timestamps.created": -1 });
db.users.createIndex({ role: 1 });
db.users.createIndex({ "activeDevices.pushToken": 1 });
db.users.createIndex({ "timestamps.deleted": 1 });

print("Creating indexes for verification_codes...");
db.verification_codes.createIndex({ "expiresAt": 1 }, { expireAfterSeconds: 0 });
db.verification_codes.createIndex({ userId: 1, type: 1 });
db.verification_codes.createIndex({ target: 1 });


print("Creating indexes for courses...");
db.courses.createIndex({ slug: 1 }, { unique: true });
db.courses.createIndex({ uuid: 1 }, { unique: true });
db.courses.createIndex({ "classification.educationLevel": 1, "classification.examType": 1 });
db.courses.createIndex({ "classification.categories": 1 });
db.courses.createIndex({ status: 1, "stats.averageRating": -1 });
db.courses.createIndex({ "audit.createdAt": -1 });
db.courses.createIndex({ "pricing.isFree": 1, status: 1 });

print("Creating indexes for resources...");
db.resources.createIndex({ uuid: 1 }, { unique: true });
db.resources.createIndex({ resourceType: 1, status: 1 });
db.resources.createIndex({ "baseMetadata.tags": 1 });
db.resources.createIndex({ "audit.createdAt": -1 });

print("Creating indexes for enrollments...");
db.enrollments.createIndex({ userId: 1, courseId: 1 }, { unique: true });
db.enrollments.createIndex({ userId: 1, "timestamps.lastAccessed": -1 });
db.enrollments.createIndex({ courseId: 1, "progress.percentage": -1 });
db.enrollments.createIndex({ "purchase.expiresAt": 1 }, { partialFilterExpression: { "purchase.type": "subscription" } });
db.enrollments.createIndex({ "progress.isCompleted": 1, "timestamps.completed": -1 });

print("Creating indexes for progress_buckets...");
db.progress_buckets.createIndex({ "metadata.userId": 1, timestamp: -1 });
db.progress_buckets.createIndex({ "metadata.enrollmentId": 1, "metadata.resourceId": 1 });

print("Creating indexes for ai_interactions_ts...");
db.ai_interactions_ts.createIndex({ "metadata.userId": 1, timestamp: -1 });
db.ai_interactions_ts.createIndex({ "metadata.sessionId": 1 });

print("Creating indexes for user_achievements...");
db.user_achievements.createIndex({ userId: 1, earnedAt: -1 });
db.user_achievements.createIndex({ "achievement.type": 1, earnedAt: -1 });

print("Creating indexes for recommendations...");
db.recommendations.createIndex({ userId: 1 }, { unique: true });
db.recommendations.createIndex({ expiresAt: 1 }, { expireAfterSeconds: 0 });

print("Creating indexes for notifications...");
db.notifications.createIndex({ userId: 1, createdAt: -1 });
db.notifications.createIndex({ "status.read": 1, userId: 1 });
db.notifications.createIndex({ expiresAt: 1 }, { expireAfterSeconds: 0 });

print("Creating indexes for offline_content...");
db.offline_content.createIndex(
  { userId: 1, resourceId: 1, "deviceInfo.deviceId": 1 }, 
  { unique: true }
);
db.offline_content.createIndex({ status: 1, "timestamps.expires": 1 });

// ============================================
// Enable Sharding (commented out for single-node)
// Uncomment these lines if using a sharded cluster
// ============================================

/*
print("Configuring sharding...");
sh.enableSharding("edulearn");
sh.shardCollection("edulearn.users", { _id: "hashed" });
sh.shardCollection("edulearn.courses", { _id: "hashed" });
sh.shardCollection("edulearn.resources", { _id: "hashed" });
sh.shardCollection("edulearn.enrollments", { userId: "hashed" });
sh.shardCollection("edulearn.user_achievements", { userId: "hashed" });
sh.shardCollection("edulearn.notifications", { userId: "hashed" });
*/


print("✅ EduLearn MongoDB setup complete!");
