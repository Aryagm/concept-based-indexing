"""Concept Index — distributable tool for building and maintaining concept indexes."""

from concept_index.tagger import read_tags, write_file_header, write_inline_tag, strip_tags
from concept_index.builder import build_index
from concept_index.updater import update_index
from concept_index.installer import install

__all__ = [
    "read_tags",
    "write_file_header",
    "write_inline_tag",
    "strip_tags",
    "build_index",
    "update_index",
    "install",
]
