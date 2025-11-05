"""File storage and job state management."""

import uuid
import json
from pathlib import Path
from typing import Dict, Any, Optional
from datetime import datetime
import aiofiles
from loguru import logger


class StorageManager:
    """Manage uploaded files and job states."""

    def __init__(self, base_path: str = "data"):
        """Initialize storage manager."""
        self.base_path = Path(base_path)
        self.uploads_dir = self.base_path / "uploads"
        self.outputs_dir = self.base_path / "outputs"
        self.jobs_dir = self.base_path / "jobs"
        self.codes_dir = self.base_path / "generated_code"

        # Create directories
        for dir_path in [self.uploads_dir, self.outputs_dir, self.jobs_dir, self.codes_dir]:
            dir_path.mkdir(parents=True, exist_ok=True)

    def generate_id(self, prefix: str = "") -> str:
        """Generate unique ID."""
        return f"{prefix}{uuid.uuid4().hex[:12]}"

    async def save_upload(self, file_content: bytes, original_filename: str) -> Dict[str, str]:
        """Save uploaded file."""
        file_id = self.generate_id("file_")
        file_path = self.uploads_dir / f"{file_id}_{original_filename}"

        async with aiofiles.open(file_path, 'wb') as f:
            await f.write(file_content)

        logger.info(f"Saved upload: {file_path}")

        return {
            "file_id": file_id,
            "file_path": str(file_path),
            "original_filename": original_filename
        }

    def save_code(self, code: str, code_id: Optional[str] = None) -> str:
        """Save generated cleaning code."""
        if code_id is None:
            code_id = self.generate_id("code_")

        code_path = self.codes_dir / f"{code_id}.py"

        with open(code_path, 'w') as f:
            f.write(code)

        logger.info(f"Saved code: {code_path}")
        return code_id

    def load_code(self, code_id: str) -> str:
        """Load generated code by ID."""
        code_path = self.codes_dir / f"{code_id}.py"

        if not code_path.exists():
            raise FileNotFoundError(f"Code not found: {code_id}")

        with open(code_path, 'r') as f:
            return f.read()

    async def save_job_state(self, job_id: str, state: Dict[str, Any]):
        """Save job state to disk."""
        job_path = self.jobs_dir / f"{job_id}.json"

        state["updated_at"] = datetime.now().isoformat()

        async with aiofiles.open(job_path, 'w') as f:
            await f.write(json.dumps(state, indent=2, default=str))

    async def load_job_state(self, job_id: str) -> Dict[str, Any]:
        """Load job state from disk."""
        job_path = self.jobs_dir / f"{job_id}.json"

        if not job_path.exists():
            raise FileNotFoundError(f"Job not found: {job_id}")

        async with aiofiles.open(job_path, 'r') as f:
            content = await f.read()
            return json.loads(content)

    def get_output_path(self, job_id: str, filename: str = "output.csv") -> str:
        """Get output path for a job."""
        return str(self.outputs_dir / f"{job_id}_{filename}")

    def cleanup_old_files(self, days: int = 7):
        """Remove files older than specified days."""
        import time

        cutoff = time.time() - (days * 86400)

        for directory in [self.uploads_dir, self.outputs_dir, self.jobs_dir]:
            for file_path in directory.iterdir():
                if file_path.stat().st_mtime < cutoff:
                    file_path.unlink()
                    logger.info(f"Cleaned up old file: {file_path}")


# Global storage instance
storage = StorageManager()
