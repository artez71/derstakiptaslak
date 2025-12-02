"""
Lightweight SQLite based data layer used by the FastAPI server.
This replaces the original Supabase/PostgREST dependency so the API
can run in the local test harness without any external services.
"""

import json
import sqlite3
import threading
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional
from zoneinfo import ZoneInfo

ISTANBUL_TZ = ZoneInfo("Europe/Istanbul")


def _utcnow() -> str:
    """Return an ISO formatted timestamp in Istanbul time."""
    return datetime.now(ISTANBUL_TZ).isoformat()


class Database:
    """Simple async-friendly database wrapper."""

    def __init__(self) -> None:
        data_dir = Path(__file__).resolve().parent
        self.db_path = data_dir / "local_data.db"
        self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.lock = threading.Lock()
        self._init_db()

    # ------------------------------------------------------------------
    # Initialisation helpers
    # ------------------------------------------------------------------
    def _init_db(self) -> None:
        """Create tables if they do not exist."""
        with self.lock:
            cursor = self.conn.cursor()
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id TEXT PRIMARY KEY,
                    username TEXT UNIQUE,
                    email TEXT UNIQUE,
                    password_hash TEXT,
                    university TEXT,
                    faculty TEXT,
                    department TEXT,
                    is_admin INTEGER DEFAULT 0,
                    is_yks_student INTEGER DEFAULT 0,
                    created_at TEXT,
                    last_question_at TEXT,
                    last_answer_at TEXT
                )
                """
            )
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS questions (
                    id TEXT PRIMARY KEY,
                    title TEXT,
                    content TEXT,
                    author_id TEXT,
                    author_username TEXT,
                    author_university TEXT,
                    author_faculty TEXT,
                    author_department TEXT,
                    category TEXT,
                    attachments TEXT,
                    created_at TEXT,
                    updated_at TEXT,
                    view_count INTEGER DEFAULT 0,
                    answer_count INTEGER DEFAULT 0,
                    like_count INTEGER DEFAULT 0
                )
                """
            )
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS answers (
                    id TEXT PRIMARY KEY,
                    question_id TEXT,
                    content TEXT,
                    author_id TEXT,
                    author_username TEXT,
                    mentioned_users TEXT,
                    attachments TEXT,
                    parent_answer_id TEXT,
                    created_at TEXT,
                    updated_at TEXT,
                    is_accepted INTEGER DEFAULT 0,
                    reply_count INTEGER DEFAULT 0
                )
                """
            )
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS notifications (
                    id TEXT PRIMARY KEY,
                    user_id TEXT,
                    type TEXT,
                    title TEXT,
                    message TEXT,
                    related_question_id TEXT,
                    related_answer_id TEXT,
                    from_user_id TEXT,
                    from_username TEXT,
                    is_read INTEGER DEFAULT 0,
                    created_at TEXT
                )
                """
            )
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS question_likes (
                    question_id TEXT,
                    user_id TEXT,
                    PRIMARY KEY (question_id, user_id)
                )
                """
            )
            self.conn.commit()

    def _execute(
        self,
        query: str,
        params: tuple = (),
        fetchone: bool = False,
        fetchall: bool = False,
    ):
        """Execute a SQL statement under a lock."""
        with self.lock:
            cursor = self.conn.execute(query, params)
            self.conn.commit()
        if fetchone:
            row = cursor.fetchone()
            return dict(row) if row else None
        if fetchall:
            return [dict(r) for r in cursor.fetchall()]
        return cursor.rowcount

    # ------------------------------------------------------------------
    # Conversion helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _parse_json(value: Optional[str], default: Any) -> Any:
        if not value:
            return default
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return default

    @staticmethod
    def _format_question(row: Dict[str, Any]) -> Dict[str, Any]:
        row = dict(row)
        row["attachments"] = Database._parse_json(row.get("attachments"), [])
        return row

    @staticmethod
    def _format_answer(row: Dict[str, Any]) -> Dict[str, Any]:
        row = dict(row)
        row["mentioned_users"] = Database._parse_json(row.get("mentioned_users"), [])
        row["attachments"] = Database._parse_json(row.get("attachments"), [])
        row["is_accepted"] = bool(row.get("is_accepted"))
        return row

    # ------------------------------------------------------------------
    # User operations
    # ------------------------------------------------------------------
    async def create_user(self, user_data: Dict[str, Any]) -> Dict[str, Any]:
        """Insert a new user."""
        data = user_data.copy()
        data.setdefault("created_at", _utcnow())
        data.setdefault("is_admin", False)
        data.setdefault("isYKSStudent", False)

        try:
            self._execute(
                """
                INSERT INTO users (
                    id, username, email, password_hash, university,
                    faculty, department, is_admin, is_yks_student,
                    created_at, last_question_at, last_answer_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    data["id"],
                    data["username"],
                    data["email"],
                    data.get("password_hash"),
                    data.get("university"),
                    data.get("faculty"),
                    data.get("department"),
                    1 if data.get("is_admin") else 0,
                    1 if data.get("isYKSStudent") else 0,
                    data.get("created_at"),
                    data.get("last_question_at"),
                    data.get("last_answer_at"),
                ),
            )
        except sqlite3.IntegrityError as exc:
            raise Exception(f"Error creating user: {exc}") from exc

        return await self.get_user_by_id(data["id"])

    async def get_user_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        row = self._execute(
            "SELECT * FROM users WHERE email = ?",
            (email,),
            fetchone=True,
        )
        return row

    async def get_user_by_username(self, username: str) -> Optional[Dict[str, Any]]:
        row = self._execute(
            "SELECT * FROM users WHERE username = ?",
            (username,),
            fetchone=True,
        )
        return row

    async def get_user_by_id(self, user_id: str) -> Optional[Dict[str, Any]]:
        row = self._execute(
            "SELECT * FROM users WHERE id = ?",
            (user_id,),
            fetchone=True,
        )
        return row

    async def update_user_last_question(self, user_id: str) -> None:
        self._execute(
            "UPDATE users SET last_question_at = ? WHERE id = ?",
            (_utcnow(), user_id),
        )

    async def update_user_last_answer(self, user_id: str) -> None:
        self._execute(
            "UPDATE users SET last_answer_at = ? WHERE id = ?",
            (_utcnow(), user_id),
        )

    # ------------------------------------------------------------------
    # Question operations
    # ------------------------------------------------------------------
    async def create_question(self, question_data: Dict[str, Any]) -> Dict[str, Any]:
        data = question_data.copy()
        data.setdefault("attachments", [])
        data.setdefault("view_count", 0)
        data.setdefault("answer_count", 0)
        data.setdefault("like_count", 0)
        data.setdefault("created_at", _utcnow())
        data.setdefault("updated_at", data["created_at"])

        self._execute(
            """
            INSERT INTO questions (
                id, title, content, author_id, author_username,
                author_university, author_faculty, author_department,
                category, attachments, created_at, updated_at,
                view_count, answer_count, like_count
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                data["id"],
                data["title"],
                data["content"],
                data["author_id"],
                data["author_username"],
                data.get("author_university"),
                data.get("author_faculty"),
                data.get("author_department"),
                data.get("category"),
                json.dumps(data.get("attachments", [])),
                data["created_at"],
                data["updated_at"],
                data.get("view_count", 0),
                data.get("answer_count", 0),
                data.get("like_count", 0),
            ),
        )

        return await self.get_question_by_id(data["id"])

    async def get_question_by_id(self, question_id: str) -> Optional[Dict[str, Any]]:
        row = self._execute(
            "SELECT * FROM questions WHERE id = ?",
            (question_id,),
            fetchone=True,
        )
        return self._format_question(row) if row else None

    async def get_questions(
        self,
        limit: int = 50,
        offset: int = 0,
        category: Optional[str] = None,
        search: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        query = "SELECT * FROM questions"
        clauses: List[str] = []
        params: List[Any] = []

        if category:
            clauses.append("category = ?")
            params.append(category)
        if search:
            clauses.append("(title LIKE ? OR content LIKE ?)")
            search_term = f"%{search}%"
            params.extend([search_term, search_term])

        if clauses:
            query += " WHERE " + " AND ".join(clauses)

        query += " ORDER BY datetime(created_at) DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])

        rows = self._execute(query, tuple(params), fetchall=True)
        return [self._format_question(row) for row in rows]

    async def update_question(self, question_id: str, update_data: Dict[str, Any]) -> bool:
        update_data = update_data.copy()
        update_data["updated_at"] = update_data.get("updated_at", _utcnow())

        fields = []
        params: List[Any] = []
        for key, value in update_data.items():
            if key == "attachments":
                value = json.dumps(value)
            fields.append(f"{key} = ?")
            params.append(value)

        params.append(question_id)
        updated = self._execute(
            f"UPDATE questions SET {', '.join(fields)} WHERE id = ?",
            tuple(params),
        )
        return updated > 0

    async def delete_question(self, question_id: str) -> bool:
        deleted = self._execute(
            "DELETE FROM questions WHERE id = ?",
            (question_id,),
        )
        if deleted:
            self._execute("DELETE FROM answers WHERE question_id = ?", (question_id,))
            self._execute("DELETE FROM question_likes WHERE question_id = ?", (question_id,))
        return deleted > 0

    async def increment_question_views(self, question_id: str) -> None:
        self._execute(
            "UPDATE questions SET view_count = view_count + 1 WHERE id = ?",
            (question_id,),
        )

    # ------------------------------------------------------------------
    # Answer operations
    # ------------------------------------------------------------------
    async def create_answer(self, answer_data: Dict[str, Any]) -> Dict[str, Any]:
        data = answer_data.copy()
        data.setdefault("created_at", _utcnow())
        data.setdefault("updated_at", data["created_at"])
        data.setdefault("mentioned_users", [])
        data.setdefault("attachments", [])

        self._execute(
            """
            INSERT INTO answers (
                id, question_id, content, author_id, author_username,
                mentioned_users, attachments, parent_answer_id,
                created_at, updated_at, is_accepted, reply_count
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                data["id"],
                data["question_id"],
                data["content"],
                data["author_id"],
                data["author_username"],
                json.dumps(data.get("mentioned_users", [])),
                json.dumps(data.get("attachments", [])),
                data.get("parent_answer_id"),
                data["created_at"],
                data["updated_at"],
                1 if data.get("is_accepted") else 0,
                data.get("reply_count", 0),
            ),
        )

        self._execute(
            "UPDATE questions SET answer_count = answer_count + 1 WHERE id = ?",
            (data["question_id"],),
        )

        return await self.get_answer_by_id(data["id"])

    async def get_answers_by_question(self, question_id: str) -> List[Dict[str, Any]]:
        rows = self._execute(
            """
            SELECT * FROM answers
            WHERE question_id = ?
            ORDER BY datetime(created_at) ASC
            """,
            (question_id,),
            fetchall=True,
        )
        return [self._format_answer(row) for row in rows]

    async def get_answer_by_id(self, answer_id: str) -> Optional[Dict[str, Any]]:
        row = self._execute(
            "SELECT * FROM answers WHERE id = ?",
            (answer_id,),
            fetchone=True,
        )
        return self._format_answer(row) if row else None

    async def update_answer(self, answer_id: str, update_data: Dict[str, Any]) -> bool:
        update_data = update_data.copy()
        update_data["updated_at"] = _utcnow()

        fields = []
        params: List[Any] = []
        for key, value in update_data.items():
            if key in {"mentioned_users", "attachments"}:
                value = json.dumps(value)
            fields.append(f"{key} = ?")
            params.append(value)

        params.append(answer_id)
        updated = self._execute(
            f"UPDATE answers SET {', '.join(fields)} WHERE id = ?",
            tuple(params),
        )
        return updated > 0

    async def delete_answer(self, answer_id: str) -> bool:
        answer = await self.get_answer_by_id(answer_id)
        deleted = self._execute("DELETE FROM answers WHERE id = ?", (answer_id,))
        if deleted and answer:
            self._execute(
                """
                UPDATE questions
                SET answer_count = CASE
                    WHEN answer_count > 0 THEN answer_count - 1
                    ELSE 0
                END
                WHERE id = ?
                """,
                (answer["question_id"],),
            )
        return deleted > 0

    # ------------------------------------------------------------------
    # Notification operations
    # ------------------------------------------------------------------
    async def create_notification(self, notification_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        data = notification_data.copy()
        data.setdefault("created_at", _utcnow())

        self._execute(
            """
            INSERT INTO notifications (
                id, user_id, type, title, message, related_question_id,
                related_answer_id, from_user_id, from_username, is_read, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                data["id"],
                data["user_id"],
                data.get("type"),
                data.get("title"),
                data.get("message"),
                data.get("related_question_id"),
                data.get("related_answer_id"),
                data.get("from_user_id"),
                data.get("from_username"),
                1 if data.get("is_read") else 0,
                data["created_at"],
            ),
        )

        return await self.get_notification_by_id(data["id"])

    async def get_notification_by_id(self, notification_id: str) -> Optional[Dict[str, Any]]:
        return self._execute(
            "SELECT * FROM notifications WHERE id = ?",
            (notification_id,),
            fetchone=True,
        )

    async def get_user_notifications(self, user_id: str, limit: int = 50) -> List[Dict[str, Any]]:
        rows = self._execute(
            """
            SELECT * FROM notifications
            WHERE user_id = ?
            ORDER BY datetime(created_at) DESC
            LIMIT ?
            """,
            (user_id, limit),
            fetchall=True,
        )
        for row in rows:
            row["is_read"] = bool(row.get("is_read"))
        return rows

    async def mark_notification_read(self, notification_id: str) -> bool:
        updated = self._execute(
            "UPDATE notifications SET is_read = 1 WHERE id = ?",
            (notification_id,),
        )
        return updated > 0

    # ------------------------------------------------------------------
    # Other helpers
    # ------------------------------------------------------------------
    async def toggle_question_like(self, question_id: str, user_id: str) -> bool:
        existing = self._execute(
            """
            SELECT 1 FROM question_likes
            WHERE question_id = ? AND user_id = ?
            """,
            (question_id, user_id),
            fetchone=True,
        )

        if existing:
            self._execute(
                "DELETE FROM question_likes WHERE question_id = ? AND user_id = ?",
                (question_id, user_id),
            )
            self._execute(
                """
                UPDATE questions
                SET like_count = CASE WHEN like_count > 0 THEN like_count - 1 ELSE 0 END
                WHERE id = ?
                """,
                (question_id,),
            )
            return False

        self._execute(
            "INSERT INTO question_likes (question_id, user_id) VALUES (?, ?)",
            (question_id, user_id),
        )
        self._execute(
            "UPDATE questions SET like_count = like_count + 1 WHERE id = ?",
            (question_id,),
        )
        return True

    async def get_leaderboard(self, limit: int = 7) -> List[Dict[str, Any]]:
        users = self._execute("SELECT * FROM users", fetchall=True)
        leaderboard: List[Dict[str, Any]] = []

        for user in users:
            q_count = self._execute(
                "SELECT COUNT(*) AS count FROM questions WHERE author_id = ?",
                (user["id"],),
                fetchone=True,
            )["count"]
            a_count = self._execute(
                "SELECT COUNT(*) AS count FROM answers WHERE author_id = ?",
                (user["id"],),
                fetchone=True,
            )["count"]

            total = (q_count or 0) + (a_count or 0)
            if total == 0:
                continue

            leaderboard.append(
                {
                    "username": user["username"],
                    "university": user.get("university"),
                    "faculty": user.get("faculty"),
                    "department": user.get("department"),
                    "question_count": q_count or 0,
                    "answer_count": a_count or 0,
                    "total_contributions": total,
                }
            )

        leaderboard.sort(
            key=lambda item: (-item["total_contributions"], item["username"])
        )
        return leaderboard[:limit]

    async def get_user_profile(self, user_id: str) -> Optional[Dict[str, Any]]:
        user = await self.get_user_by_id(user_id)
        if not user:
            return None

        q_count = self._execute(
            "SELECT COUNT(*) AS count FROM questions WHERE author_id = ?",
            (user_id,),
            fetchone=True,
        )["count"]
        a_count = self._execute(
            "SELECT COUNT(*) AS count FROM answers WHERE author_id = ?",
            (user_id,),
            fetchone=True,
        )["count"]

        recent_questions = self._execute(
            """
            SELECT * FROM questions
            WHERE author_id = ?
            ORDER BY datetime(created_at) DESC
            LIMIT 5
            """,
            (user_id,),
            fetchall=True,
        )
        recent_answers = self._execute(
            """
            SELECT * FROM answers
            WHERE author_id = ?
            ORDER BY datetime(created_at) DESC
            LIMIT 5
            """,
            (user_id,),
            fetchall=True,
        )

        return {
            "user": {
                "id": user["id"],
                "username": user["username"],
                "email": user["email"],
                "university": user["university"],
                "faculty": user["faculty"],
                "department": user["department"],
                "created_at": user["created_at"],
            },
            "stats": {
                "question_count": q_count or 0,
                "answer_count": a_count or 0,
            },
            "recent_questions": [
                self._format_question(row) for row in recent_questions
            ],
            "recent_answers": [self._format_answer(row) for row in recent_answers],
        }


# Singleton instance used by the FastAPI app
db = Database()
