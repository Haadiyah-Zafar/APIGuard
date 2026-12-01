"""Record observations for two in-memory course serializers and a skipped test."""
import argparse
from pathlib import Path

from apiguard.recorder import EvidenceRecorder


def full_record(student):
    return dict(student)


def public_record(student):
    return {field: student[field] for field in ("name", "course")}


def capture_suite(serializer, path):
    recorder = EvidenceRecorder("course-records")
    if serializer is not None:
        student = {"name": "Demo Student", "course": "Information Security", "grade": "A"}
        returned = serializer(student)
        recorder.record("record-fields", "response_fields", status=200, returned_fields=sorted(returned))
    recorder.save(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("artifacts/course-demo"))
    args = parser.parse_args()
    for version, serializer in [("before", full_record), ("after", public_record), ("skipped", None)]:
        path = args.out / f"{version}.json"
        capture_suite(serializer, path)
        print(path)


if __name__ == "__main__":
    main()
