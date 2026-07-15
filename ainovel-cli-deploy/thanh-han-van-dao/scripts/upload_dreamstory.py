#!/usr/bin/env python3
"""
Upload chapters from ainovel-cli output to DreamStory Firebase Firestore.
Watches the chapters/ directory and uploads new ones incrementally.
"""

import json
import os
import sys
import time
import glob
from datetime import datetime

import firebase_admin
from firebase_admin import credentials, firestore

# Config
STORY_TITLE = "Thanh Hàn Vấn Đạo"
STORY_AUTHOR = "Cố Thanh Hàn"
STORY_DESCRIPTION = """Cố Thanh Hàn, một người hiện đại xuyên không, sống 500 năm nhục nhã ở Huyền Thiên Giới. Cuối đời, hắn lấy được Luân Hồi Ma Chủng ở Cấm Địa Táng Tiên, bị truy sát và kích hoạt nó để trọng sinh về ngày đầu nhập môn Huyền Thanh Tông.

Kiếp này, hắn mang theo ký ức 500 năm — biết ai sẽ phản bội, ai sẽ die, ai sẽ thành đại đế. Nhưng hắn không ngờ rằng mỗi thay đổi nhỏ đều kéo theo sai lệch không lường trước, và đằng sau tất cả là một bàn cờ lớn mà hắn từng là quân cờ."""
STORY_GENRES = ["Tiên Hiệp", "Trọng Sinh", "Huyền Huyễn"]

WORKSPACE_DIR = sys.argv[1] if len(sys.argv) > 1 else "/workspace"
STATE_FILE = os.path.join(WORKSPACE_DIR, ".dreamstory_upload_state.json")


def init_firebase():
    """Initialize Firebase Admin SDK"""
    cred_path = "/root/secrets/dreamstory-firebase-service-account.json"
    if not os.path.exists(cred_path):
        print(f"❌ Service account not found: {cred_path}")
        sys.exit(1)
    
    try:
        cred = credentials.Certificate(cred_path)
        firebase_admin.initialize_app(cred)
    except ValueError:
        # Already initialized
        pass
    return firestore.client()


def get_or_create_story(db):
    """Get existing story by title or create new one. Returns story_id."""
    # Look for existing story with this title
    stories = db.collection("stories").where("title", "==", STORY_TITLE).get()
    for s in stories:
        data = s.to_dict()
        print(f"📚 Found existing story: {s.id} ({data.get('totalChapters', 0)} chapters)")
        return s.id, data.get("totalChapters", 0)
    
    # Create new story
    story_data = {
        "title": STORY_TITLE,
        "author": STORY_AUTHOR,
        "description": STORY_DESCRIPTION,
        "genre": STORY_GENRES,
        "status": "ongoing",
        "totalChapters": 0,
        "latestChapterNumber": 0,
        "views": 0,
        "createdAt": firestore.SERVER_TIMESTAMP,
        "updatedAt": firestore.SERVER_TIMESTAMP,
        "uploadedBy": "ainovel-cli",
    }
    story_ref = db.collection("stories").add(story_data)
    story_id = story_ref[1].id
    print(f"🆕 Created new story: {story_id}")
    return story_id, 0


def read_state(story_id):
    """Read last uploaded chapter number from state file"""
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE) as f:
            state = json.load(f)
        if state.get("story_id") == story_id:
            return state.get("last_uploaded", 0)
    return 0


def save_state(story_id, last_uploaded):
    """Save last uploaded chapter number to state file"""
    state = {"story_id": story_id, "last_uploaded": last_uploaded, "updated_at": datetime.now().isoformat()}
    with open(STATE_FILE, "w") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def chapter_sort_key(chapter_file):
    """Extract chapter number from filename like '01.md' or '1.md'"""
    basename = os.path.basename(chapter_file)
    num = basename.replace(".md", "")
    try:
        return int(num)
    except ValueError:
        return 9999


def read_chapter_content(chapter_file):
    """Read a chapter .md file, extract title and content"""
    with open(chapter_file, "r", encoding="utf-8") as f:
        content = f.read()
    
    # Try to extract title from first line
    lines = content.strip().split("\n")
    title = ""
    body = content
    
    if lines and (lines[0].startswith("# ") or lines[0].startswith("## ")):
        title = lines[0].lstrip("#").strip()
        body = "\n".join(lines[1:]).strip()
    
    # Clean markdown headers within body
    body = body.replace("\n# ", "\n\n").replace("\n## ", "\n\n").replace("\n### ", "\n\n")
    
    return title, body


def upload_new_chapters(db, story_id, chapters_dir, from_chapter=0):
    """Upload new chapters from disk to Firestore"""
    chapter_files = sorted(glob.glob(os.path.join(chapters_dir, "*.md")), key=chapter_sort_key)
    
    new_chapters = 0
    for cf in chapter_files:
        ch_num = chapter_sort_key(cf)
        if ch_num <= from_chapter:
            continue
        
        title, content = read_chapter_content(cf)
        word_count = len(content.replace(" ", ""))
        
        # Use chapter number as custom chapterNumber for the title
        chapter_title = title or f"Chương {ch_num}"
        
        chapter_data = {
            "chapterNumber": ch_num,
            "title": chapter_title,
            "content": content,
            "wordCount": word_count,
            "createdAt": firestore.SERVER_TIMESTAMP,
        }
        
        try:
            db.collection("stories").document(story_id).collection("chapters").add(chapter_data)
            print(f"  ✅ Chương {ch_num}: \"{chapter_title}\" ({word_count} chữ)")
            new_chapters += 1
        except Exception as e:
            print(f"  ❌ Chương {ch_num}: Lỗi upload - {e}")
    
    if new_chapters > 0:
        # Update story totals
        last_ch = max(chapter_sort_key(cf) for cf in chapter_files)
        db.collection("stories").document(story_id).update({
            "totalChapters": firestore.Increment(new_chapters),
            "latestChapterNumber": last_ch,
            "updatedAt": firestore.SERVER_TIMESTAMP,
        })
        
        save_state(story_id, last_ch)
        print(f"\n📤 Uploaded {new_chapters} new chapters. Latest: chương {last_ch}")
    else:
        print("📭 No new chapters to upload.")
    
    return new_chapters


def main():
    print("=" * 50)
    print("📖 DreamStory Uploader — Thanh Hàn Vấn Đạo")
    print("=" * 50)
    
    db = init_firebase()
    story_id, existing_chapters = get_or_create_story(db)
    last_uploaded = read_state(story_id)
    
    chapters_dir = os.path.join(WORKSPACE_DIR, "output", "novel", "chapters")
    if not os.path.exists(chapters_dir):
        print(f"📁 Chapters directory not found. Creating: {chapters_dir}")
        os.makedirs(chapters_dir, exist_ok=True)
    
    start_from = max(existing_chapters, last_uploaded)
    print(f"\n📂 Watching: {chapters_dir}")
    print(f"📊 Existing on DreamStory: {existing_chapters} chapters")
    print(f"📝 Last uploaded from state: chương {last_uploaded}")
    print(f"🎯 Will upload from chương {start_from + 1}\n")
    
    upload_new_chapters(db, story_id, chapters_dir, start_from)
    
    # Watch mode: poll every 60 seconds for new chapters
    watch = os.environ.get("WATCH", "0") == "1"
    if watch:
        print("\n🔄 Watch mode enabled. Polling every 60s...")
        while True:
            time.sleep(60)
            last = read_state(story_id) or start_from
            count = upload_new_chapters(db, story_id, chapters_dir, last)
            if count > 0:
                print(f"[{datetime.now().strftime('%H:%M:%S')}] Uploaded {count} new chapters")
    
    print(f"\n🎉 Done! Xem tại: https://dreamstory.online/#/story/{story_id}")


if __name__ == "__main__":
    main()
