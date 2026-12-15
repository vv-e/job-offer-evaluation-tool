"""Local JSON storage for the job offers entered in the app."""

import json
import os
import tempfile
from contextlib import contextmanager
from dataclasses import asdict
from pathlib import Path

from Offer import Offer
from input_formatter import read_offer_json, validate_offer


MAX_OFFERS = 10


class OfferLimitError(ValueError):
    """Adding another offer would exceed the collection limit."""


class OfferStoreDataError(ValueError):
    """The existing collection could not be decoded or validated."""


@contextmanager
def _lock_collection(path: Path):
    # Lock a separate file because the collection file is replaced on each save.
    with path.with_name(path.name + ".lock").open("a+b") as lock:
        if os.name == "nt":
            import msvcrt

            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl

            fcntl.flock(lock, fcntl.LOCK_EX)
        yield


class OfferStore:
    def __init__(self, path: str | Path):
        self.path = Path(path)

    def list_offers(self) -> list[Offer]:
        """Return offers in save order, including an existing single-offer file."""
        try:
            data = read_offer_json(self.path)
            if isinstance(data, dict):
                data = [data]
            if not isinstance(data, list):
                raise ValueError("Expected a JSON array of job offers.")
            return [validate_offer(record) for record in data]
        except FileNotFoundError:
            return []
        except (ValueError, RecursionError) as error:
            raise OfferStoreDataError(f"Could not read the saved offers: {error}") from error

    def add_offer(self, data: dict) -> Offer:
        """Append a valid offer and enforce the limit before replacing the collection."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with _lock_collection(self.path):
            offers = self.list_offers()
            if len(offers) >= MAX_OFFERS:
                raise OfferLimitError(f"You can save up to {MAX_OFFERS} offers. Your collection is full.")
            offer = validate_offer(data, for_save=True)
            offers.append(offer)
            self._write_offers(offers)
        return offer

    def delete_offer(self, index: int) -> Offer:
        """Delete and return one offer by its zero-based position in the saved list."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with _lock_collection(self.path):
            offers = self.list_offers()
            if index < 0 or index >= len(offers):
                raise IndexError("Saved offer not found.")
            deleted = offers.pop(index)
            self._write_offers(offers)
        return deleted

    def update_offer(self, index: int, data: dict) -> Offer:
        """Replace one saved offer in place and return the validated replacement."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with _lock_collection(self.path):
            offers = self.list_offers()
            if index < 0 or index >= len(offers):
                raise IndexError("Saved offer not found.")
            updated = validate_offer(data, for_save=True)
            offers[index] = updated
            self._write_offers(offers)
        return updated

    def _write_offers(self, offers: list[Offer]) -> None:
        # A temporary file in the same directory makes the replacement atomic.
        temp_file = tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=self.path.parent, delete=False
        )
        temp_path = Path(temp_file.name)
        try:
            with temp_file:
                json.dump([asdict(offer) for offer in offers], temp_file, indent=2)
                temp_file.write("\n")
                temp_file.flush()
                os.fsync(temp_file.fileno())
            os.replace(temp_path, self.path)
        finally:
            temp_path.unlink(missing_ok=True)
