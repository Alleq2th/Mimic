import os
from abc import ABC, abstractmethod
from typing import Optional


class StorageInterface(ABC):
    """Abstract interface for storing and retrieving media assets, generated videos, audio and project files."""

    @abstractmethod
    def save_file(self, content: bytes, destination_key: str, content_type: str = "application/octet-stream") -> str:
        """Stores raw bytes and returns the stored asset reference/URL."""
        pass

    @abstractmethod
    def save_video(self, job_id: str, local_video_path: str) -> str:
        """Saves a rendered video file for a job and returns its URL/reference."""
        pass

    @abstractmethod
    def save_audio(self, job_id: str, local_audio_path: str) -> str:
        """Saves an audio asset for a job and returns its URL/reference."""
        pass

    @abstractmethod
    def save_frame(self, job_id: str, frame_index: int, local_frame_path: str) -> str:
        """Saves an extracted or rendered frame image and returns its relative storage key."""
        pass

    @abstractmethod
    def get_file_path(self, file_key: str) -> Optional[str]:
        """Returns the local path if available, or None for remote storage."""
        pass

    @abstractmethod
    def get_file_url(self, file_key: str) -> str:
        """Returns public or download URL for the asset."""
        pass

    @abstractmethod
    def delete_file(self, file_key: str) -> bool:
        """Deletes file by key."""
        pass

    @abstractmethod
    def file_exists(self, file_key: str) -> bool:
        """Checks if file exists in storage."""
        pass
