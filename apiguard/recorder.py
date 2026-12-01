"""Capture normalized facts from an existing application test suite."""
import json
import os
from copy import deepcopy
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock

from .checks import CASE_ID, validate_facts


class EvidenceRecorder:
    """One instance per suite run. For parallel processes, use separate output files."""

    def __init__(self, group):
        if not isinstance(group, str) or not CASE_ID.fullmatch(group):
            raise ValueError("Expected a short source group ID")
        self.group = group
        self._observations = {}
        self._lock = Lock()

    def record(self, case_id, check, **facts):
        if not isinstance(case_id, str) or not CASE_ID.fullmatch(case_id):
            raise ValueError("Expected a short case ID")
        snapshot = deepcopy(facts)
        validate_facts(check, snapshot)
        with self._lock:
            if case_id in self._observations:
                raise ValueError(f"Already recorded case {case_id}")
            self._observations[case_id] = snapshot

    def save(self, path):
        """Publish a complete snapshot atomically, even when replacing a previous export."""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with self._lock:
            payload = {"group": self.group, "observations": [
                {"case": case, "facts": self._observations[case]} for case in sorted(self._observations)
            ]}
            temp = None
            try:
                with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as stream:
                    temp = Path(stream.name)
                    json.dump(payload, stream, indent=2, allow_nan=False)
                    stream.write("\n")
                os.replace(temp, path)
            finally:
                if temp is not None:
                    temp.unlink(missing_ok=True)
