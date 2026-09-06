"""Document Approval Queue.

Manages human-in-the-loop approval for generated documents
before they are used in applications.
"""
import json
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Dict, List, Optional

from ..config import get_data_dir


class ApprovalStatus(Enum):
    """Status of a document in the approval queue."""

    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    EDITED = "edited"


class ApprovalQueue:
    """Manages document approval workflow."""

    def __init__(self):
        self.queue_dir = get_data_dir() / "approval_queue"
        self.queue_dir.mkdir(exist_ok=True)
        self._ensure_index()

    def _ensure_index(self):
        """Ensure the queue index file exists."""
        index_path = self.queue_dir / "index.json"
        if not index_path.exists():
            index_path.write_text("[]", encoding="utf-8")

    def _load_index(self) -> List[Dict]:
        """Load the queue index."""
        index_path = self.queue_dir / "index.json"
        with open(index_path, encoding="utf-8") as f:
            return json.load(f)

    def _save_index(self, index: List[Dict]):
        """Save the queue index."""
        index_path = self.queue_dir / "index.json"
        with open(index_path, "w", encoding="utf-8") as f:
            json.dump(index, f, indent=2)

    def add_document(
        self,
        doc_type: str,
        job_title: str,
        company: str,
        content: str,
        job_url: str = None,
        quality_score: int = None,
    ) -> str:
        """
        Add a generated document to the approval queue.

        Returns:
            Document ID for tracking.
        """
        doc_id = f"{doc_type}_{company}_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}"

        # Save content to file
        content_path = self.queue_dir / f"{doc_id}.txt"
        content_path.write_text(content, encoding="utf-8")

        # Add to index
        index = self._load_index()
        entry = {
            "id": doc_id,
            "doc_type": doc_type,
            "job_title": job_title,
            "company": company,
            "job_url": job_url,
            "quality_score": quality_score,
            "status": ApprovalStatus.PENDING.value,
            "content_path": str(content_path),
            "created_at": datetime.now(timezone.utc).isoformat(),
            "reviewed_at": None,
            "reviewer_notes": None,
        }
        index.append(entry)
        self._save_index(index)

        return doc_id

    def get_pending(self) -> List[Dict]:
        """Get all documents pending approval."""
        index = self._load_index()
        return [
            entry for entry in index
            if entry["status"] == ApprovalStatus.PENDING.value
        ]

    def get_all(self) -> List[Dict]:
        """Get all documents in the queue."""
        return self._load_index()

    def get_document(self, doc_id: str) -> Optional[Dict]:
        """Get a specific document entry."""
        index = self._load_index()
        for entry in index:
            if entry["id"] == doc_id:
                return entry
        return None

    def get_content(self, doc_id: str) -> Optional[str]:
        """Get the content of a document."""
        entry = self.get_document(doc_id)
        if not entry:
            return None
        content_path = Path(entry["content_path"])
        if content_path.exists():
            return content_path.read_text(encoding="utf-8")
        return None

    def approve(self, doc_id: str, notes: str = None) -> bool:
        """Approve a document."""
        return self._update_status(
            doc_id, ApprovalStatus.APPROVED, notes
        )

    def reject(self, doc_id: str, notes: str = None) -> bool:
        """Reject a document."""
        return self._update_status(
            doc_id, ApprovalStatus.REJECTED, notes
        )

    def approve_all(self) -> int:
        """Approve all pending documents. Returns count approved."""
        pending = self.get_pending()
        count = 0
        for entry in pending:
            if self.approve(entry["id"]):
                count += 1
        return count

    def _update_status(
        self,
        doc_id: str,
        status: ApprovalStatus,
        notes: str = None,
    ) -> bool:
        """Update a document's status."""
        index = self._load_index()
        for entry in index:
            if entry["id"] == doc_id:
                entry["status"] = status.value
                entry["reviewed_at"] = datetime.now(timezone.utc).isoformat()
                if notes:
                    entry["reviewer_notes"] = notes
                self._save_index(index)
                return True
        return False

    def get_stats(self) -> Dict:
        """Get queue statistics."""
        index = self._load_index()
        return {
            "total": len(index),
            "pending": sum(
                1 for e in index
                if e["status"] == ApprovalStatus.PENDING.value
            ),
            "approved": sum(
                1 for e in index
                if e["status"] == ApprovalStatus.APPROVED.value
            ),
            "rejected": sum(
                1 for e in index
                if e["status"] == ApprovalStatus.REJECTED.value
            ),
        }
