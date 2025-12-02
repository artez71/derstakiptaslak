"""
Storage helper that works with Supabase when credentials are provided
and transparently falls back to using the local filesystem otherwise.
"""

import os
from pathlib import Path
from typing import Any, Dict, List, Optional


class Storage:
    """Unified storage abstraction."""

    def __init__(self) -> None:
        self.base_path = Path(__file__).resolve().parent / "uploads"
        self.base_path.mkdir(exist_ok=True)

        supabase_available = all(
            [
                os.environ.get("SUPABASE_URL"),
                os.environ.get("SUPABASE_ANON_KEY"),
                os.environ.get("SUPABASE_SERVICE_ROLE_KEY"),
            ]
        )
        if supabase_available:
            try:
                from supabase_client import supabase_admin

                self.storage = supabase_admin.storage
                self.use_supabase = True
            except Exception:
                # If anything goes wrong we silently fall back to local files.
                self.storage = None
                self.use_supabase = False
        else:
            self.storage = None
            self.use_supabase = False

    # ------------------------------------------------------------------
    # Local helper utilities
    # ------------------------------------------------------------------
    def _local_save(
        self, folder_parts: List[str], filename: str, file_content: bytes
    ) -> Dict[str, Any]:
        target_dir = self.base_path.joinpath(*folder_parts)
        target_dir.mkdir(parents=True, exist_ok=True)
        file_path = target_dir / filename
        with open(file_path, "wb") as file_handle:
            file_handle.write(file_content)

        relative_path = file_path.relative_to(self.base_path.parent)
        public_url = f"/{relative_path.as_posix()}"
        return {
            "success": True,
            "file_path": str(relative_path),
            "public_url": public_url,
            "signed_url": public_url,
        }

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    async def upload_avatar(
        self,
        user_id: str,
        file_content: bytes,
        filename: str,
        content_type: str,
    ) -> Dict[str, Any]:
        """Upload user avatar and return public URL."""
        if self.use_supabase and self.storage:
            try:
                file_path = f"{user_id}/{filename}"
                self.storage.from_("avatars").upload(
                    file_path,
                    file_content,
                    {"content-type": content_type, "upsert": "true"},
                )
                public_url = self.storage.from_("avatars").get_public_url(file_path)
                return {"success": True, "file_path": file_path, "public_url": public_url}
            except Exception as exc:  # pragma: no cover - best effort
                return {"success": False, "error": str(exc)}

        return self._local_save(["avatars", user_id], filename, file_content)

    async def upload_question_attachment(
        self,
        user_id: str,
        question_id: str,
        file_content: bytes,
        filename: str,
        content_type: str,
    ) -> Dict[str, Any]:
        """Upload attachment for a question."""
        if self.use_supabase and self.storage:
            try:
                file_path = f"{user_id}/{question_id}/{filename}"
                self.storage.from_("question-attachments").upload(
                    file_path,
                    file_content,
                    {"content-type": content_type},
                )
                signed = self.storage.from_("question-attachments").create_signed_url(
                    file_path, 86400
                )
                return {
                    "success": True,
                    "file_path": file_path,
                    "signed_url": signed.get("signedURL"),
                    "filename": filename,
                }
            except Exception as exc:  # pragma: no cover - best effort
                return {"success": False, "error": str(exc)}

        return self._local_save(
            ["question-attachments", user_id, question_id], filename, file_content
        )

    async def upload_answer_attachment(
        self,
        user_id: str,
        answer_id: str,
        file_content: bytes,
        filename: str,
        content_type: str,
    ) -> Dict[str, Any]:
        """Upload attachment for an answer."""
        if self.use_supabase and self.storage:
            try:
                file_path = f"{user_id}/{answer_id}/{filename}"
                self.storage.from_("answer-attachments").upload(
                    file_path,
                    file_content,
                    {"content-type": content_type},
                )
                signed = self.storage.from_("answer-attachments").create_signed_url(
                    file_path, 86400
                )
                return {
                    "success": True,
                    "file_path": file_path,
                    "signed_url": signed.get("signedURL"),
                    "filename": filename,
                }
            except Exception as exc:  # pragma: no cover - best effort
                return {"success": False, "error": str(exc)}

        return self._local_save(
            ["answer-attachments", user_id, answer_id], filename, file_content
        )

    async def get_question_attachments(
        self, user_id: str, question_id: str
    ) -> List[Dict[str, Any]]:
        if self.use_supabase and self.storage:
            try:
                folder_path = f"{user_id}/{question_id}"
                files = self.storage.from_("question-attachments").list(folder_path)
                attachments = []
                for file in files:
                    signed = self.storage.from_("question-attachments").create_signed_url(
                        f"{folder_path}/{file['name']}", 3600
                    )
                    attachments.append(
                        {
                            "name": file["name"],
                            "size": file.get("metadata", {}).get("size", 0),
                            "url": signed.get("signedURL"),
                        }
                    )
                return attachments
            except Exception:  # pragma: no cover - best effort
                return []

        target_dir = self.base_path / "question-attachments" / user_id / question_id
        if not target_dir.exists():
            return []

        attachments = []
        for file_path in target_dir.iterdir():
            relative = file_path.relative_to(self.base_path.parent)
            attachments.append(
                {
                    "name": file_path.name,
                    "size": file_path.stat().st_size,
                    "url": f"/{relative.as_posix()}",
                }
            )
        return attachments

    async def delete_file(self, bucket: str, file_path: str) -> bool:
        if self.use_supabase and self.storage:
            try:
                self.storage.from_(bucket).remove([file_path])
                return True
            except Exception:  # pragma: no cover - best effort
                return False

        target = self.base_path / bucket / file_path
        if not target.exists():
            target = self.base_path.parent / file_path
        if target.exists():
            target.unlink()
            return True
        return False


# Singleton
storage = Storage()
