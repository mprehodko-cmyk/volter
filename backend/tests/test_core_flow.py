from __future__ import annotations

import os
import uuid
from pathlib import Path

os.environ.setdefault("DATABASE_URL", "sqlite:///./data/test_volter.db")
os.environ.setdefault("AUTO_CREATE_SCHEMA", "true")
os.environ.setdefault("SEED_TEST_USERS", "true")
os.environ.setdefault("SEED_CONTENT", "true")
os.environ.setdefault("SECRET_KEY", "test-secret")

db_path = Path("data/test_volter.db")
if db_path.exists():
    db_path.unlink()

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


def test_register_task_submit_and_rating_flow():
    login = f"flow_{uuid.uuid4().hex[:8]}"
    with TestClient(app) as client:
        register = client.post(
            "/api/auth/register",
            json={
                "login": login,
                "password": "123456",
                "fullname": "Flow User",
                "class": "10",
                "birthdate": "2008-01-01",
            },
        )
        assert register.status_code == 200
        assert register.json()["total_points"] == 0

        tasks = client.get("/api/tasks")
        assert tasks.status_code == 200
        assert len(tasks.json()) > 0

        first_task = next(task for task in tasks.json() if task["code"] == "ALG-001")
        detail = client.get(f"/api/tasks/{first_task['id']}")
        assert detail.status_code == 200
        assert "options" in detail.json()

        submit = client.post(
            f"/api/tasks/{first_task['id']}/submit",
            json={"answer": "A", "time_spent_sec": 20, "hint_used": False},
        )
        assert submit.status_code == 200
        body = submit.json()
        assert body["correct"] is True
        assert body["score"] > 0

        rating = client.get("/api/ratings/me")
        assert rating.status_code == 200
        assert rating.json()["total_points"] >= body["score"]

        recommendations = client.get("/api/tasks/recommended")
        assert recommendations.status_code == 200
        assert "recommended_tasks" in recommendations.json()

        path = client.get("/api/tasks/path")
        assert path.status_code == 200
        assert "steps" in path.json()

        logout = client.post("/api/auth/logout")
        assert logout.status_code == 200

        after_logout = client.get("/api/me")
        assert after_logout.status_code == 401


def test_social_discussion_flow():
    with TestClient(app) as client:
        login = client.post("/api/auth/login", json={"login": "user1", "password": "123456"})
        assert login.status_code == 200

        created = client.post(
            "/api/social/discussions",
            json={"title": "Нужна помощь с алгоритмом", "body": "Почему порядок шагов важен?"},
        )
        assert created.status_code == 200
        thread_id = created.json()["id"]

        reply = client.post(
            f"/api/social/discussions/{thread_id}/messages",
            json={"body": "Потому что следующий шаг часто зависит от предыдущего."},
        )
        assert reply.status_code == 200

        detail = client.get(f"/api/social/discussions/{thread_id}")
        assert detail.status_code == 200
        assert len(detail.json()["messages"]) == 2


def test_admin_crud_video_upload_and_teacher_analytics():
    suffix = uuid.uuid4().hex[:8]
    with TestClient(app) as client:
        login = client.post("/api/auth/login", json={"login": "admin", "password": "admin123"})
        assert login.status_code == 200

        block = client.post(
            "/api/admin/blocks",
            json={
                "code": f"T{suffix}",
                "title": "Тестовый блок",
                "description": "Блок для проверки CRUD",
                "order_index": 99,
            },
        )
        assert block.status_code == 200
        block_id = block.json()["id"]

        lesson = client.post(
            "/api/admin/lessons",
            json={
                "block_id": block_id,
                "title": "Тестовый урок",
                "summary": "Короткое описание",
                "content": "Контент урока",
                "difficulty": "easy",
                "topic": f"topic-{suffix}",
                "order_index": 1,
            },
        )
        assert lesson.status_code == 200
        lesson_id = lesson.json()["id"]

        task = client.post(
            "/api/admin/tasks",
            json={
                "lesson_id": lesson_id,
                "code": f"TASK-{suffix}",
                "type": "single_choice",
                "title": "Проверочный вопрос",
                "prompt": "Выбери правильный вариант",
                "explanation": "A является правильным вариантом",
                "difficulty": "easy",
                "topic": f"topic-{suffix}",
                "points": 5,
                "options": [
                    {"label": "A", "text": "Правильно", "is_correct": True, "order_index": 1},
                    {"label": "B", "text": "Неверно", "is_correct": False, "order_index": 2},
                ],
                "hints": [{"text": "Нужен вариант A", "penalty_points": 1, "order_index": 1}],
            },
        )
        assert task.status_code == 200
        assert task.json()["code"] == f"TASK-{suffix}"

        achievement = client.post(
            "/api/admin/achievements",
            json={
                "code": f"Z{suffix}",
                "title": "Тестовое достижение",
                "description": "Проверка CRUD достижений",
                "points": 1,
                "badge_text": "T",
                "category": "test",
                "trigger_metric": "solved_tasks",
                "trigger_threshold": 999,
            },
        )
        assert achievement.status_code == 200

        video = client.post(
            "/api/admin/videos",
            data={"lesson_id": str(lesson_id)},
            files={"file": ("lesson.mp4", b"fake-video-bytes", "video/mp4")},
        )
        assert video.status_code == 200
        video_body = video.json()
        assert video_body["bucket"] == "volter-videos"
        assert video_body["object_key"].startswith("videos/")
        assert video_body["url"].startswith("http://127.0.0.1:9000/volter-videos/videos/")

        bad_video = client.post(
            "/api/admin/videos",
            data={"lesson_id": str(lesson_id)},
            files={"file": ("lesson.txt", b"not-video", "text/plain")},
        )
        assert bad_video.status_code == 422

        analytics = client.get("/api/teacher/classes/10/analytics/topics")
        assert analytics.status_code == 200
        assert "topics" in analytics.json()

        timeline = client.get("/api/teacher/classes/10/analytics/timeline")
        assert timeline.status_code == 200
        assert "days" in timeline.json()

        export = client.get("/api/teacher/classes/10/analytics/export.csv")
        assert export.status_code == 200
        assert "user_id,fullname,class" in export.text


def test_logout_all_revokes_other_sessions():
    with TestClient(app) as first, TestClient(app) as second:
        assert first.post("/api/auth/login", json={"login": "user1", "password": "123456"}).status_code == 200
        assert second.post("/api/auth/login", json={"login": "user1", "password": "123456"}).status_code == 200

        assert first.get("/api/me").status_code == 200
        assert second.get("/api/me").status_code == 200

        logout_all = first.post("/api/auth/logout-all")
        assert logout_all.status_code == 200
        assert logout_all.json()["revoked"] >= 2

        assert second.get("/api/me").status_code == 401
