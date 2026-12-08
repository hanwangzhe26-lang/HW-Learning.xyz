"""Opaque media identity for detecting a replacement without exposing private asset IDs."""
import hashlib


def media_revision(lesson_id, asset_id):
    return hashlib.sha256(('lesson-media:' + lesson_id + ':' + (asset_id or '')).encode()).hexdigest()
