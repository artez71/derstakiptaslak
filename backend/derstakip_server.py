"""
Basit Ders Takip API'si
Özellikler:
- Kayıt & giriş (öğrenci / öğretmen rolleri)
- Ders planı takibi
- Öğrenci-öğretmen mesajlaşma
- Öğretmen duyuru / bildirim paylaşımı
"""

from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Optional
from zoneinfo import ZoneInfo
import sqlite3
import uuid
import os
import json
import random

import jwt
from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from passlib.context import CryptContext
from pydantic import BaseModel, EmailStr

# Zaman ve güvenlik ayarları
ISTANBUL_TZ = ZoneInfo("Europe/Istanbul")
SECRET_KEY = os.environ.get("DERSTAKIP_SECRET", "ders-takip-secret-key")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24


def now_tr() -> str:
    """Istanbul zaman damgası."""
    return datetime.now(ISTANBUL_TZ).isoformat()

def _next_occurrence(recurrence_days: List[str], start_time: str) -> datetime:
    """Seçilen günler ve başlangıç saati için bir sonraki dersi hesapla (TR saati)."""
    day_to_idx = {
        "mon": 0,
        "tue": 1,
        "wed": 2,
        "thu": 3,
        "fri": 4,
        "sat": 5,
        "sun": 6,
    }
    now_dt = datetime.now(ISTANBUL_TZ)
    try:
        hour, minute = [int(x) for x in start_time.split(":")]
    except Exception:
        hour, minute = 9, 0
    today_idx = now_dt.weekday()
    candidates = []
    for d in recurrence_days:
        if d not in day_to_idx:
            continue
        target_idx = day_to_idx[d]
        delta_days = (target_idx - today_idx) % 7
        candidate_date = now_dt.date() + timedelta(days=delta_days)
        candidate_dt = datetime.combine(candidate_date, datetime.min.time()).replace(
            hour=hour, minute=minute, tzinfo=ISTANBUL_TZ
        )
        if candidate_dt <= now_dt:
            candidate_dt += timedelta(days=7)
        candidates.append(candidate_dt)
    if not candidates:
        return now_dt
    return min(candidates)


# ------------------------------------------------------------------------------
# Veri katmanı
# ------------------------------------------------------------------------------
class DersTakipDB:
    """SQLite tabanlı hafif veri katmanı."""

    def __init__(self) -> None:
        base = Path(__file__).resolve().parent
        self.db_path = base / "derstakip.db"
        self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._init_db()

    def _init_db(self) -> None:
        cur = self.conn.cursor()
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                name TEXT,
                email TEXT UNIQUE,
                password_hash TEXT,
                role TEXT,
                created_at TEXT,
                email_verified INTEGER DEFAULT 1
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS lessons (
                id TEXT PRIMARY KEY,
                title TEXT,
                description TEXT,
                scheduled_at TEXT,
                end_at TEXT,
                status TEXT,
                owner_id TEXT,
                teacher_id TEXT,
                join_code TEXT,
                start_time TEXT,
                end_time TEXT,
                recurrence_type TEXT,
                recurrence_days TEXT,
                is_active INTEGER,
                created_at TEXT,
                updated_at TEXT
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS lesson_requests (
                id TEXT PRIMARY KEY,
                lesson_id TEXT,
                user_id TEXT,
                status TEXT,
                created_at TEXT
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS messages (
                id TEXT PRIMARY KEY,
                from_user_id TEXT,
                to_user_id TEXT,
                content TEXT,
                created_at TEXT
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS announcements (
                id TEXT PRIMARY KEY,
                teacher_id TEXT,
                title TEXT,
                body TEXT,
                created_at TEXT
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS email_verifications (
                id TEXT PRIMARY KEY,
                user_id TEXT,
                code TEXT,
                kind TEXT,
                expires_at TEXT,
                used INTEGER DEFAULT 0,
                created_at TEXT
            )
            """
        )
        self.conn.commit()
        self._ensure_column("users", "email_verified", "INTEGER DEFAULT 1")
        self._ensure_column("lessons", "join_code", "TEXT")
        self._ensure_column("lessons", "end_at", "TEXT")
        self._ensure_column("lessons", "recurrence_type", "TEXT")
        self._ensure_column("lessons", "recurrence_days", "TEXT")
        self._ensure_column("lessons", "is_active", "INTEGER DEFAULT 1")
        self._ensure_column("lessons", "start_time", "TEXT")
        self._ensure_column("lessons", "end_time", "TEXT")
        self._ensure_column("lessons", "recurrence_times", "TEXT")
        self._backfill_join_codes()
        self._backfill_end_times()
        self._backfill_is_active()
        self._backfill_times()

    def _ensure_column(self, table: str, column: str, col_type: str) -> None:
        cur = self.conn.execute(f"PRAGMA table_info({table})")
        cols = [row["name"] for row in cur.fetchall()]
        if column not in cols:
            self.conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {col_type}")
            self.conn.commit()

    def _backfill_join_codes(self) -> None:
        cur = self.conn.execute(
            "SELECT id FROM lessons WHERE join_code IS NULL OR join_code = ''"
        )
        missing = [row["id"] for row in cur.fetchall()]
        for lesson_id in missing:
            code = self.generate_join_code()
            self.conn.execute(
                "UPDATE lessons SET join_code = ? WHERE id = ?", (code, lesson_id)
            )
        if missing:
            self.conn.commit()

    def generate_join_code(self) -> str:
        """6 karakterlik paylaşımlı ders kodu üretir."""
        while True:
            candidate = uuid.uuid4().hex[:6].upper()
            cur = self.conn.execute(
                "SELECT 1 FROM lessons WHERE join_code = ?", (candidate,)
            )
            if not cur.fetchone():
                return candidate

    def _backfill_end_times(self) -> None:
        cur = self.conn.execute(
            "SELECT id, scheduled_at FROM lessons WHERE end_at IS NULL OR end_at = ''"
        )
        rows = cur.fetchall()
        for row in rows:
            end_time = self._default_end_time(row["scheduled_at"])
            self.conn.execute(
                "UPDATE lessons SET end_at = ? WHERE id = ?", (end_time, row["id"])
            )
        if rows:
            self.conn.commit()

    def _backfill_is_active(self) -> None:
        # Eski kayıtlar için varsayılan aktiflik ve tekrarlama alanlarını doldur.
        self.conn.execute(
            """
            UPDATE lessons
            SET is_active = COALESCE(is_active, 1),
                recurrence_type = COALESCE(recurrence_type, 'single'),
                recurrence_days = COALESCE(recurrence_days, '[]')
            WHERE is_active IS NULL
               OR recurrence_type IS NULL
               OR recurrence_days IS NULL
            """
        )
        self.conn.commit()

    def _backfill_times(self) -> None:
        cur = self.conn.execute("SELECT id, scheduled_at, end_at, start_time, end_time, recurrence_times FROM lessons")
        rows = cur.fetchall()
        for row in rows:
            start_time = row["start_time"]
            end_time = row["end_time"]
            recurrence_times = row["recurrence_times"]
            if not start_time and row["scheduled_at"]:
                try:
                    start_time = row["scheduled_at"][11:16]
                except Exception:
                    start_time = None
            if not end_time and row["end_at"]:
                try:
                    end_time = row["end_at"][11:16]
                except Exception:
                    end_time = None
            if start_time or end_time:
                self.conn.execute(
                    "UPDATE lessons SET start_time = COALESCE(?, start_time), end_time = COALESCE(?, end_time) WHERE id = ?",
                    (start_time, end_time, row["id"]),
                )
            if recurrence_times is None:
                self.conn.execute(
                    "UPDATE lessons SET recurrence_times = ? WHERE id = ?",
                    (json.dumps({}), row["id"]),
                )
        self.conn.commit()

    def _default_end_time(self, scheduled_at: str) -> str:
        """Bitiş saatini, verilen başlangıçtan 1 saat sonrası olarak hesaplar."""
        try:
            start_dt = datetime.fromisoformat(scheduled_at)
        except ValueError:
            start_dt = datetime.now(ISTANBUL_TZ)
        if start_dt.tzinfo is None:
            start_dt = start_dt.replace(tzinfo=ISTANBUL_TZ)
        return (start_dt + timedelta(hours=1)).isoformat()

    # Kullanıcı işlemleri
    def get_user_by_email(self, email: str) -> Optional[dict]:
        cur = self.conn.execute("SELECT * FROM users WHERE email = ?", (email,))
        row = cur.fetchone()
        return dict(row) if row else None

    def get_user_by_id(self, user_id: str) -> Optional[dict]:
        cur = self.conn.execute("SELECT * FROM users WHERE id = ?", (user_id,))
        row = cur.fetchone()
        return dict(row) if row else None

    def create_user(self, name: str, email: str, password_hash: str, role: str) -> dict:
        user_id = str(uuid.uuid4())
        created_at = now_tr()
        self.conn.execute(
            """
            INSERT INTO users (id, name, email, password_hash, role, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (user_id, name, email, password_hash, role, created_at),
        )
        self.conn.commit()
        return {
            "id": user_id,
            "name": name,
            "email": email,
            "role": role,
            "created_at": created_at,
            "email_verified": False,
        }

    def delete_user(self, user_id: str) -> bool:
        cur = self.conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
        self.conn.commit()
        return cur.rowcount > 0

    def list_teachers(self) -> List[dict]:
        cur = self.conn.execute("SELECT id, name, email, role, created_at FROM users WHERE role = 'teacher'")
        return [dict(r) for r in cur.fetchall()]

    # Ders işlemleri
    def create_lesson(
        self,
        title: str,
        description: str,
        scheduled_at: str,
        end_at: Optional[str],
        status: str,
        owner_id: str,
        teacher_id: Optional[str],
        join_code: Optional[str] = None,
        recurrence_type: str = "single",
        recurrence_days: Optional[List[str]] = None,
        is_active: int = 1,
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        recurrence_times: Optional[dict] = None,
    ) -> dict:
        lesson_id = str(uuid.uuid4())
        created_at = now_tr()
        join_code_val = join_code or self.generate_join_code()
        end_at_val = end_at or self._default_end_time(scheduled_at)
        recurrence_days = recurrence_days or []
        recurrence_times = recurrence_times or {}
        self.conn.execute(
            """
            INSERT INTO lessons (
                id,
                title,
                description,
                scheduled_at,
                end_at,
                status,
                owner_id,
                teacher_id,
                join_code,
                start_time,
                end_time,
                recurrence_times,
                recurrence_type,
                recurrence_days,
                is_active,
                created_at,
                updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                lesson_id,
                title,
                description,
                scheduled_at,
                end_at_val,
                status,
                owner_id,
                teacher_id,
                join_code_val,
                start_time,
                end_time,
                json.dumps(recurrence_times),
                recurrence_type,
                json.dumps(recurrence_days),
                is_active,
                created_at,
                created_at,
            ),
        )
        self.conn.commit()
        return self.get_lesson(lesson_id)

    def get_lesson(self, lesson_id: str) -> Optional[dict]:
        cur = self.conn.execute("SELECT * FROM lessons WHERE id = ?", (lesson_id,))
        row = cur.fetchone()
        return self._format_lesson_row(row)

    def get_lesson_by_code(self, join_code: str) -> Optional[dict]:
        cur = self.conn.execute(
            "SELECT * FROM lessons WHERE join_code = ?", (join_code,)
        )
        row = cur.fetchone()
        return self._format_lesson_row(row)

    def list_all_lessons(self) -> List[dict]:
        cur = self.conn.execute(
            """
            SELECT * FROM lessons
            ORDER BY scheduled_at ASC
            """
        )
        return [self._format_lesson_row(r) for r in cur.fetchall()]

    def list_lessons_for_user(self, user_id: str, role: str) -> List[dict]:
        if role == "teacher":
            cur = self.conn.execute(
                """
                SELECT * FROM lessons
                WHERE is_active = 1 AND (teacher_id = ? OR owner_id = ?)
                ORDER BY scheduled_at ASC
                """,
                (user_id, user_id),
            )
        else:
            cur = self.conn.execute(
                """
                SELECT * FROM lessons
                WHERE owner_id = ? AND is_active = 1
                ORDER BY scheduled_at ASC
                """,
                (user_id,),
            )
        return [self._format_lesson_row(r) for r in cur.fetchall()]

    def list_lessons_for_student_requests(self, user_id: str) -> List[dict]:
        """Öğrencinin talep ettiği dersleri (durumuyla birlikte) getirir."""
        cur = self.conn.execute(
            """
            SELECT l.*, lr.status as request_status
            FROM lesson_requests lr
            JOIN lessons l ON l.id = lr.lesson_id
            WHERE lr.user_id = ? AND l.is_active = 1
            ORDER BY datetime(l.scheduled_at) ASC
            """,
            (user_id,),
        )
        return [self._format_lesson_row(r) for r in cur.fetchall()]

    def update_lesson(self, lesson_id: str, updates: dict) -> Optional[dict]:
        fields = []
        params = []
        for key, val in updates.items():
            fields.append(f"{key} = ?")
            params.append(val)
        params.append(now_tr())
        params.append(lesson_id)
        self.conn.execute(
            f"UPDATE lessons SET {', '.join(fields)}, updated_at = ? WHERE id = ?",
            tuple(params),
        )
        self.conn.commit()
        return self.get_lesson(lesson_id)

    def end_lesson(self, lesson_id: str) -> Optional[dict]:
        """Dersi sonlandırır, aktiflik kapatılır."""
        self.conn.execute(
            """
            UPDATE lessons
            SET is_active = 0, status = 'done', updated_at = ?
            WHERE id = ?
            """,
            (now_tr(), lesson_id),
        )
        self.conn.commit()
        return self.get_lesson(lesson_id)

    def delete_lesson(self, lesson_id: str) -> bool:
        """Dersi ve ilişkili talepleri siler."""
        self.conn.execute("DELETE FROM lesson_requests WHERE lesson_id = ?", (lesson_id,))
        cur = self.conn.execute("DELETE FROM lessons WHERE id = ?", (lesson_id,))
        self.conn.commit()
        return cur.rowcount > 0

    def _format_lesson_row(self, row: Optional[sqlite3.Row]) -> Optional[dict]:
        if not row:
            return None
        data = dict(row)
        try:
            data["recurrence_days"] = (
                json.loads(data.get("recurrence_days") or "[]")
                if "recurrence_days" in data
                else []
            )
        except Exception:
            data["recurrence_days"] = []
        data["is_active"] = bool(data.get("is_active", 1))
        data["start_time"] = data.get("start_time")
        data["end_time"] = data.get("end_time")
        try:
            data["recurrence_times"] = (
                json.loads(data.get("recurrence_times") or "{}")
                if "recurrence_times" in data
                else {}
            )
        except Exception:
            data["recurrence_times"] = {}
        return data

    # Katılım istekleri
    def get_request(self, lesson_id: str, user_id: str) -> Optional[dict]:
        cur = self.conn.execute(
            "SELECT * FROM lesson_requests WHERE lesson_id = ? AND user_id = ?",
            (lesson_id, user_id),
        )
        row = cur.fetchone()
        return dict(row) if row else None

    def add_request(self, lesson_id: str, user_id: str) -> dict:
        existing = self.get_request(lesson_id, user_id)
        if existing:
            return existing
        req_id = str(uuid.uuid4())
        created_at = now_tr()
        self.conn.execute(
            """
            INSERT INTO lesson_requests (id, lesson_id, user_id, status, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (req_id, lesson_id, user_id, "pending", created_at),
        )
        self.conn.commit()
        return self.get_request(lesson_id, user_id)

    def update_request_status(self, lesson_id: str, user_id: str, status: str) -> dict:
        self.conn.execute(
            "UPDATE lesson_requests SET status = ? WHERE lesson_id = ? AND user_id = ?",
            (status, lesson_id, user_id),
        )
        self.conn.commit()
        return self.get_request(lesson_id, user_id)

    def remove_student(self, lesson_id: str, user_id: str) -> bool:
        cur = self.conn.execute(
            "DELETE FROM lesson_requests WHERE lesson_id = ? AND user_id = ?",
            (lesson_id, user_id),
        )
        self.conn.commit()
        return cur.rowcount > 0

    def list_requests_for_teacher(self, teacher_id: str) -> List[dict]:
        cur = self.conn.execute(
            """
            SELECT lr.*, u.name as student_name, u.email as student_email, l.title as lesson_title
            FROM lesson_requests lr
            JOIN lessons l ON l.id = lr.lesson_id
            JOIN users u ON u.id = lr.user_id
            WHERE l.teacher_id = ? AND l.is_active = 1
            ORDER BY lr.created_at DESC
            """,
            (teacher_id,),
        )
        return [dict(r) for r in cur.fetchall()]

    def list_students_for_lesson(self, lesson_id: str) -> List[dict]:
        cur = self.conn.execute(
            """
            SELECT lr.user_id, u.name, u.email, lr.status, lr.created_at
            FROM lesson_requests lr
            JOIN users u ON u.id = lr.user_id
            WHERE lr.lesson_id = ? AND lr.status = 'approved'
            ORDER BY lr.created_at DESC
            """,
            (lesson_id,),
        )
        return [dict(r) for r in cur.fetchall()]

    def list_users(self) -> List[dict]:
        cur = self.conn.execute(
            "SELECT id, name, email, role, created_at FROM users ORDER BY created_at DESC"
        )
        return [dict(r) for r in cur.fetchall()]

    def create_verification(self, user_id: str, code: str, kind: str, expires_at: str):
        ver_id = str(uuid.uuid4())
        created_at = now_tr()
        self.conn.execute(
            """
            INSERT INTO email_verifications (id, user_id, code, kind, expires_at, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (ver_id, user_id, code, kind, expires_at, created_at),
        )
        self.conn.commit()
        return ver_id

    def get_verification(self, user_id: str, code: str, kind: str):
        cur = self.conn.execute(
            """
            SELECT * FROM email_verifications
            WHERE user_id = ? AND code = ? AND kind = ? AND used = 0
            """,
            (user_id, code, kind),
        )
        row = cur.fetchone()
        return dict(row) if row else None

    def mark_verification_used(self, ver_id: str):
        self.conn.execute("UPDATE email_verifications SET used = 1 WHERE id = ?", (ver_id,))
        self.conn.commit()

    def set_email_verified(self, user_id: str):
        self.conn.execute("UPDATE users SET email_verified = 1 WHERE id = ?", (user_id,))
        self.conn.commit()

    def get_request_status(self, lesson_id: str, user_id: str) -> Optional[str]:
        req = self.get_request(lesson_id, user_id)
        return req["status"] if req else None

    # Mesajlaşma
    def add_message(self, from_user_id: str, to_user_id: str, content: str) -> dict:
        msg_id = str(uuid.uuid4())
        created_at = now_tr()
        self.conn.execute(
            """
            INSERT INTO messages (id, from_user_id, to_user_id, content, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (msg_id, from_user_id, to_user_id, content, created_at),
        )
        self.conn.commit()
        return {
            "id": msg_id,
            "from_user_id": from_user_id,
            "to_user_id": to_user_id,
            "content": content,
            "created_at": created_at,
        }

    def list_messages_between(self, user_a: str, user_b: str) -> List[dict]:
        cur = self.conn.execute(
            """
            SELECT * FROM messages
            WHERE (from_user_id = ? AND to_user_id = ?)
               OR (from_user_id = ? AND to_user_id = ?)
            ORDER BY created_at ASC
            """,
            (user_a, user_b, user_b, user_a),
        )
        return [dict(r) for r in cur.fetchall()]

    # Duyurular
    def add_announcement(self, teacher_id: str, title: str, body: str) -> dict:
        ann_id = str(uuid.uuid4())
        created_at = now_tr()
        self.conn.execute(
            """
            INSERT INTO announcements (id, teacher_id, title, body, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (ann_id, teacher_id, title, body, created_at),
        )
        self.conn.commit()
        return {
            "id": ann_id,
            "teacher_id": teacher_id,
            "title": title,
            "body": body,
            "created_at": created_at,
        }

    def list_announcements(self) -> List[dict]:
        cur = self.conn.execute(
            """
            SELECT a.*, u.name as teacher_name
            FROM announcements a
            LEFT JOIN users u ON u.id = a.teacher_id
            ORDER BY a.created_at DESC
            """
        )
        return [dict(r) for r in cur.fetchall()]


db = DersTakipDB()

# Varsayılan bir öğretmen oluşturalım
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def ensure_seed_teacher() -> dict:
    teacher = db.get_user_by_email("ogretmen@demo.com")
    if teacher:
        return teacher
    password_hash = pwd_context.hash("hocam123")
    return db.create_user(
        name="Demo Öğretmen",
        email="ogretmen@demo.com",
        password_hash=password_hash,
        role="teacher",
    )


def ensure_seed_admin() -> dict:
    admin = db.get_user_by_email("admin@demo.com")
    if admin:
        return admin
    password_hash = pwd_context.hash("admin123")
    return db.create_user(
        name="Müdür Admin",
        email="admin@demo.com",
        password_hash=password_hash,
        role="admin",
    )


seed_teacher = ensure_seed_teacher()
seed_admin = ensure_seed_admin()

def _generate_code() -> str:
    return "".join(str(random.randint(0, 9)) for _ in range(6))

# ------------------------------------------------------------------------------
# Şema modelleri
# ------------------------------------------------------------------------------
class RegisterRequest(BaseModel):
    name: str
    email: EmailStr
    password: str
    role: str = "student"
    bot_check: bool = False


class LoginRequest(BaseModel):
    email: EmailStr
    password: str
    bot_check: bool = False


class LessonRequest(BaseModel):
    title: str
    description: Optional[str] = None
    scheduled_at: Optional[str] = None
    end_at: Optional[str] = None
    teacher_id: Optional[str] = None
    join_code: Optional[str] = None
    recurrence_type: str = "weekly"  # single | weekly
    recurrence_days: Optional[List[str]] = None
    start_time: str
    end_time: str
    recurrence_times: Optional[dict] = None


class LessonUpdateRequest(BaseModel):
    status: Optional[str] = None
    description: Optional[str] = None
    scheduled_at: Optional[str] = None
    end_at: Optional[str] = None
    teacher_id: Optional[str] = None


class JoinDecision(BaseModel):
    status: str


class MessageRequest(BaseModel):
    to_user_id: str
    content: str


class AnnouncementRequest(BaseModel):
    title: str
    body: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: dict


# ------------------------------------------------------------------------------
# Kimlik doğrulama yardımcıları
# ------------------------------------------------------------------------------
security = HTTPBearer()


def create_access_token(data: dict) -> str:
    to_encode = data.copy()
    expire = datetime.now(ISTANBUL_TZ) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
) -> dict:
    token = credentials.credentials
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id: str = payload.get("sub")
        if user_id is None:
            raise HTTPException(status_code=401, detail="Yetkisiz istek")
        user = db.get_user_by_id(user_id)
        if not user:
            raise HTTPException(status_code=401, detail="Kullanıcı bulunamadı")
        return user
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Token doğrulanamadı")


# ------------------------------------------------------------------------------
# FastAPI kurulumu
# ------------------------------------------------------------------------------
app = FastAPI(title="Ders Takip API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.post("/api/auth/register", response_model=TokenResponse)
def register(data: RegisterRequest):
    if data.role not in {"student", "teacher", "admin"}:
        raise HTTPException(status_code=400, detail="Rol student, teacher veya admin olmalıdır")
    if not data.bot_check:
        raise HTTPException(status_code=400, detail="Bot kontrolü başarısız")
    existing = db.get_user_by_email(data.email)
    if existing:
        raise HTTPException(status_code=400, detail="Bu e-posta ile kayıt var")

    password_hash = pwd_context.hash(data.password)
    user = db.create_user(
        name=data.name,
        email=data.email,
        password_hash=password_hash,
        role=data.role,
    )
    token = create_access_token({"sub": user["id"], "role": user["role"]})
    return TokenResponse(access_token=token, user=user)


@app.post("/api/auth/login", response_model=TokenResponse)
def login(data: LoginRequest):
    if not data.bot_check:
        raise HTTPException(status_code=400, detail="Bot kontrolü başarısız")
    user = db.get_user_by_email(data.email)
    if not user or not pwd_context.verify(data.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="E-posta veya şifre hatalı")
    token = create_access_token({"sub": user["id"], "role": user["role"]})
    return TokenResponse(access_token=token, user=user)


# Doğrulama/sıfırlama uçları devre dışı (gereksiz)


@app.get("/api/me")
def me(current_user: dict = Depends(get_current_user)):
    return current_user


@app.get("/api/teachers")
def teachers():
    return {"teachers": db.list_teachers()}


@app.post("/api/admin/teachers")
def create_teacher_admin(
    data: RegisterRequest, current_user: dict = Depends(get_current_user)
):
    if current_user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Sadece admin öğretmen ekleyebilir")
    if db.get_user_by_email(data.email):
        raise HTTPException(status_code=400, detail="Bu e-posta ile kayıt var")
    password_hash = pwd_context.hash(data.password)
    teacher = db.create_user(
        name=data.name,
        email=data.email,
        password_hash=password_hash,
        role="teacher",
    )
    return teacher


@app.get("/api/lessons/{lesson_id}/students")
def lesson_students(lesson_id: str, current_user: dict = Depends(get_current_user)):
    lesson = db.get_lesson(lesson_id)
    if not lesson:
        raise HTTPException(status_code=404, detail="Ders bulunamadı")
    if current_user["role"] not in {"teacher", "admin"}:
        raise HTTPException(status_code=403, detail="Yetkiniz yok")
    if current_user["role"] == "teacher" and current_user["id"] not in {
        lesson["teacher_id"],
        lesson["owner_id"],
    }:
        raise HTTPException(status_code=403, detail="Bu ders için yetkin yok")
    return {"students": db.list_students_for_lesson(lesson_id)}


@app.post("/api/lessons/{lesson_id}/students/{user_id}/remove")
def remove_student_from_lesson(
    lesson_id: str, user_id: str, current_user: dict = Depends(get_current_user)
):
    lesson = db.get_lesson(lesson_id)
    if not lesson:
        raise HTTPException(status_code=404, detail="Ders bulunamadı")
    if current_user["role"] not in {"teacher", "admin"}:
        raise HTTPException(status_code=403, detail="Yetkin yok")
    if current_user["role"] == "teacher" and current_user["id"] not in {
        lesson["teacher_id"],
        lesson["owner_id"],
    }:
        raise HTTPException(status_code=403, detail="Bu ders için yetkin yok")
    removed = db.remove_student(lesson_id, user_id)
    if not removed:
        raise HTTPException(status_code=404, detail="Kullanıcı bulunamadı")
    return {"status": "removed"}


@app.get("/api/admin/users")
def admin_list_users(current_user: dict = Depends(get_current_user)):
    if current_user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Sadece admin kullanıcıları görebilir")
    return {"users": db.list_users()}


@app.delete("/api/admin/users/{user_id}")
def delete_user_admin(user_id: str, current_user: dict = Depends(get_current_user)):
    if current_user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Sadece admin kullanıcı silebilir")
    target = db.get_user_by_id(user_id)
    if not target:
        raise HTTPException(status_code=404, detail="Kullanıcı bulunamadı")
    if target.get("role") == "admin":
        raise HTTPException(status_code=400, detail="Admin hesapları silinemez")
    removed = db.delete_user(user_id)
    if not removed:
        raise HTTPException(status_code=500, detail="Silme işlemi başarısız")
    return {"status": "deleted", "user_id": user_id}


@app.get("/api/lessons")
def list_lessons(current_user: dict = Depends(get_current_user)):
    if current_user["role"] == "admin":
        lessons = db.list_all_lessons()
        return {"lessons": lessons}
    if current_user["role"] == "teacher":
        lessons = db.list_lessons_for_user(current_user["id"], current_user["role"])
        return {"lessons": lessons}

    # Öğrenciler sadece talep ettiği (pending/approved/rejected) dersleri görür.
    lessons = db.list_lessons_for_student_requests(current_user["id"])
    return {"lessons": lessons}


@app.post("/api/lessons")
def create_lesson(req: LessonRequest, current_user: dict = Depends(get_current_user)):
    if current_user["role"] not in {"teacher", "admin"}:
        raise HTTPException(status_code=403, detail="Sadece öğretmen ya da admin ders oluşturabilir")
    teacher_id = req.teacher_id or seed_teacher["id"]
    if current_user["role"] == "teacher":
        teacher_id = current_user["id"]
    if teacher_id and not db.get_user_by_id(teacher_id):
        raise HTTPException(status_code=404, detail="Öğretmen bulunamadı")
    if req.join_code:
        existing = db.get_lesson_by_code(req.join_code)
        if existing:
            raise HTTPException(status_code=400, detail="Bu ders kodu zaten kullanılıyor")
    recurrence_type = req.recurrence_type or "single"
    recurrence_days = req.recurrence_days or []
    if recurrence_type not in {"single", "weekly"}:
        raise HTTPException(status_code=400, detail="Tekrarlama tipi single veya weekly olmalı")
    if recurrence_type == "weekly" and not recurrence_days:
        raise HTTPException(status_code=400, detail="Haftalık ders için gün seçmelisin")
    if recurrence_type == "single":
        recurrence_days = []
    if not req.start_time or not req.end_time:
        raise HTTPException(status_code=400, detail="Başlangıç ve bitiş saati zorunlu")
    # Haftalıkta her gün için ayrı saatler zorunlu
    recurrence_times = req.recurrence_times or {}
    if recurrence_type == "weekly":
        cleaned = {}
        for d in recurrence_days:
            slot = recurrence_times.get(d)
            if not slot or not slot.get("start_time") or not slot.get("end_time"):
                raise HTTPException(status_code=400, detail=f"{d} günü için saat aralığı gerekli")
            cleaned[d] = {
                "start_time": slot["start_time"],
                "end_time": slot["end_time"],
            }
        recurrence_times = cleaned

    # İlk seansı konumlandır
    if recurrence_type == "weekly":
        first_day = recurrence_days[0]
        first_start = recurrence_times[first_day]["start_time"]
        base_start = _next_occurrence(recurrence_days, first_start)
        try:
            end_hour, end_min = [int(x) for x in recurrence_times[first_day]["end_time"].split(":")]
        except Exception:
            end_hour, end_min = base_start.hour + 1, base_start.minute
    else:
        if req.scheduled_at:
            try:
                dt = datetime.fromisoformat(req.scheduled_at)
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=ISTANBUL_TZ)
                else:
                    dt = dt.astimezone(ISTANBUL_TZ)
                base_start = dt
            except Exception:
                raise HTTPException(status_code=400, detail="Tarih formatı geçersiz")
        else:
            today = datetime.now(ISTANBUL_TZ)
            try:
                h, m = [int(x) for x in req.start_time.split(":")]
            except Exception:
                h, m = 9, 0
            base_start = today.replace(hour=h, minute=m, second=0, microsecond=0)
            if base_start <= today:
                base_start = base_start + timedelta(days=1)
        try:
            end_hour, end_min = [int(x) for x in req.end_time.split(":")]
        except Exception:
            end_hour, end_min = base_start.hour + 1, base_start.minute

    base_end = base_start.replace(hour=end_hour, minute=end_min)
    if base_end <= base_start:
        base_end += timedelta(hours=1)
    lesson = db.create_lesson(
        title=req.title,
        description=req.description or "",
        scheduled_at=base_start.isoformat(),
        end_at=base_end.isoformat(),
        status="planned",
        owner_id=current_user["id"],
        teacher_id=teacher_id,
        join_code=req.join_code,
        recurrence_type=recurrence_type,
        recurrence_days=recurrence_days,
        start_time=req.start_time,
        end_time=req.end_time,
        recurrence_times=recurrence_times,
    )
    return lesson


@app.patch("/api/lessons/{lesson_id}")
def update_lesson(
    lesson_id: str, req: LessonUpdateRequest, current_user: dict = Depends(get_current_user)
):
    lesson = db.get_lesson(lesson_id)
    if not lesson:
        raise HTTPException(status_code=404, detail="Ders bulunamadı")

    if current_user["role"] not in {"teacher", "admin"}:
        raise HTTPException(status_code=403, detail="Sadece öğretmen ya da admin güncelleyebilir")
    if current_user["id"] not in {lesson["owner_id"], lesson.get("teacher_id")}:
        raise HTTPException(status_code=403, detail="Bu dersi güncelleme yetkin yok")

    updates = {}
    if req.status:
        updates["status"] = req.status
    if req.description is not None:
        updates["description"] = req.description
    if req.scheduled_at:
        updates["scheduled_at"] = req.scheduled_at
    if req.end_at:
        updates["end_at"] = req.end_at
    if req.teacher_id:
        if not db.get_user_by_id(req.teacher_id):
            raise HTTPException(status_code=404, detail="Öğretmen bulunamadı")
        updates["teacher_id"] = req.teacher_id

    if not updates:
        return lesson
    updated = db.update_lesson(lesson_id, updates)
    return updated


@app.post("/api/lessons/{lesson_id}/end")
def end_lesson(lesson_id: str, current_user: dict = Depends(get_current_user)):
    lesson = db.get_lesson(lesson_id)
    if not lesson:
        raise HTTPException(status_code=404, detail="Ders bulunamadı")
    if current_user["role"] not in {"teacher", "admin"}:
        raise HTTPException(status_code=403, detail="Sadece öğretmen ya da admin sonlandırabilir")
    if current_user["id"] not in {lesson["owner_id"], lesson.get("teacher_id")}:
        raise HTTPException(status_code=403, detail="Bu dersi sonlandırma yetkin yok")
    if not lesson.get("is_active", True):
        return lesson
    ended = db.end_lesson(lesson_id)
    return ended


@app.delete("/api/lessons/{lesson_id}")
def delete_lesson(lesson_id: str, current_user: dict = Depends(get_current_user)):
    lesson = db.get_lesson(lesson_id)
    if not lesson:
        raise HTTPException(status_code=404, detail="Ders bulunamadı")
    if current_user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Sadece admin ders silebilir")
    if lesson.get("is_active", True):
        raise HTTPException(status_code=400, detail="Önce dersi sonlandır")
    removed = db.delete_lesson(lesson_id)
    if not removed:
        raise HTTPException(status_code=500, detail="Silme başarısız")
    return {"status": "deleted", "lesson_id": lesson_id}


@app.post("/api/messages")
def send_message(req: MessageRequest, current_user: dict = Depends(get_current_user)):
    if not db.get_user_by_id(req.to_user_id):
        raise HTTPException(status_code=404, detail="Alıcı bulunamadı")
    msg = db.add_message(
        from_user_id=current_user["id"],
        to_user_id=req.to_user_id,
        content=req.content.strip(),
    )
    return msg


@app.get("/api/messages")
def get_messages(with_user: str, current_user: dict = Depends(get_current_user)):
    if not db.get_user_by_id(with_user):
        raise HTTPException(status_code=404, detail="Kullanıcı bulunamadı")
    messages = db.list_messages_between(current_user["id"], with_user)
    return {"messages": messages}


@app.get("/api/announcements")
def list_announcements():
    return {"announcements": db.list_announcements()}


@app.post("/api/announcements")
def create_announcement(
    req: AnnouncementRequest, current_user: dict = Depends(get_current_user)
):
    if current_user["role"] not in {"teacher", "admin"}:
        raise HTTPException(status_code=403, detail="Sadece öğretmen ya da admin duyuru gönderebilir")
    ann = db.add_announcement(
        teacher_id=current_user["id"], title=req.title, body=req.body
    )
    ann["teacher_name"] = current_user.get("name")
    return ann


@app.post("/api/lessons/{lesson_id}/request")
def request_join(lesson_id: str, current_user: dict = Depends(get_current_user)):
    lesson = db.get_lesson(lesson_id) or db.get_lesson_by_code(lesson_id)
    if not lesson:
        raise HTTPException(status_code=404, detail="Ders bulunamadı")
    if not lesson.get("is_active", True):
        raise HTTPException(status_code=400, detail="Ders sonlandırılmış")
    if current_user["role"] != "student":
        raise HTTPException(status_code=403, detail="Sadece öğrenciler talep gönderebilir")
    req = db.add_request(lesson["id"], current_user["id"])
    return req


@app.get("/api/lesson-requests")
def list_join_requests(current_user: dict = Depends(get_current_user)):
    if current_user["role"] == "teacher":
        return {"requests": db.list_requests_for_teacher(current_user["id"])}
    if current_user["role"] == "admin":
        # Admin tüm talepleri görebilsin
        teacher_ids = [t["id"] for t in db.list_teachers()]
        all_reqs = []
        for tid in teacher_ids:
            all_reqs.extend(db.list_requests_for_teacher(tid))
        return {"requests": all_reqs}
    raise HTTPException(status_code=403, detail="Sadece öğretmen veya admin görebilir")


@app.patch("/api/lessons/{lesson_id}/requests/{user_id}")
def decide_join_request(
    lesson_id: str,
    user_id: str,
    decision: JoinDecision,
    current_user: dict = Depends(get_current_user),
):
    lesson = db.get_lesson(lesson_id)
    if not lesson:
        raise HTTPException(status_code=404, detail="Ders bulunamadı")
    if current_user["role"] not in {"teacher", "admin"}:
        raise HTTPException(status_code=403, detail="Yetkiniz yok")
    if current_user["role"] == "teacher" and current_user["id"] not in {
        lesson["teacher_id"],
        lesson["owner_id"],
    }:
        raise HTTPException(status_code=403, detail="Yetkiniz yok")
    if decision.status not in {"approved", "rejected"}:
        raise HTTPException(status_code=400, detail="Status approved/rejected olmalı")
    if not db.get_request(lesson_id, user_id):
        raise HTTPException(status_code=404, detail="Talep bulunamadı")
    return db.update_request_status(lesson_id, user_id, decision.status)


@app.get("/")
def root():
    return {
        "message": "Ders Takip API çalışıyor",
        "default_teacher": {"email": seed_teacher["email"], "password": "hocam123"},
    }
