#!/usr/bin/env python3
"""Test upload: tạo truyện mới + upload 1 chapter lên DreamStory Firestore"""

import json
import os
from datetime import datetime

import firebase_admin
from firebase_admin import credentials, firestore

# Init Firebase
cred_path = "/root/secrets/dreamstory-firebase-service-account.json"
cred = credentials.Certificate(cred_path)
firebase_admin.initialize_app(cred)
db = firestore.client()

# 1. Tạo truyện mới
story_data = {
    "title": "Chuyện test của Alicia",
    "author": "Alicia",
    "description": "Một truyện ngắn test thử upload từ script Python lên DreamStory.",
    "genre": ["Tiên Hiệp", "Hài Hước"],
    "status": "ongoing",
    "totalChapters": 0,
    "latestChapterNumber": 0,
    "views": 0,
    "createdAt": firestore.SERVER_TIMESTAMP,
    "updatedAt": firestore.SERVER_TIMESTAMP,
    "uploadedBy": "test-script",
}

story_ref = db.collection("stories").add(story_data)
story_id = story_ref[1].id
print(f"✅ Đã tạo truyện: {story_id}")
print(f"   Title: {story_data['title']}")

# 2. Upload chapter 1
chapter_data = {
    "chapterNumber": 1,
    "title": "Lời chào đầu tiên",
    "content": """Một buổi sáng mùa thu, khi những tia nắng đầu tiên len lỏi qua khung cửa sổ, nàng tỉnh dậy với cảm giác là lạ. Căn phòng vẫn như mọi ngày, nhưng hôm nay có điều gì đó khác biệt.

Nàng bước xuống giường, đôi chân trần chạm nhẹ lên sàn gỗ mát lạnh. Tiếng chim hót líu lo bên ngoài như đang chào đón một ngày mới.

"Kìa, dậy rồi à?"

Giọng nói quen thuộc vang lên sau lưng. Nàng quay lại, mỉm cười.

"Ừ, anh dậy lâu chưa?"

Đó là câu hỏi đơn giản nhất, nhưng lại mở đầu cho một hành trình dài...

(P/s: Đây là chapter test do Alicia viết để kiểm tra pipeline upload lên DreamStory.)""",
    "wordCount": 278,
    "createdAt": firestore.SERVER_TIMESTAMP,
}

chapter_ref = db.collection("stories").document(story_id).collection("chapters").add(chapter_data)
chapter_id = chapter_ref[1].id
print(f"✅ Đã upload chapter: {chapter_id}")
print(f"   Chương 1: {chapter_data['title']} ({chapter_data['wordCount']} chữ)")

# 3. Update totalChapters trên story doc
db.collection("stories").document(story_id).update({
    "totalChapters": 1,
    "latestChapterNumber": 1,
    "updatedAt": firestore.SERVER_TIMESTAMP,
})
print(f"✅ Đã cập nhật totalChapters = 1")

print(f"\n🎉 Hoàn tất! Xem tại: https://dreamstory.online/#/story/{story_id}")
