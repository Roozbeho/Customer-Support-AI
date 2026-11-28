"""Pinned Hub files used to build an allowlisted local loader view."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

TARANEH_REVISION = "876da71621f711fbd41e63310c166614caef0b31"
MIZAN_REVISION = "d7fd7e656d1388c5f1c96b4528b41e48a501b0fe"
MIZAN_LOADER_SHA256 = "0e304cf7c6500e8bb59bef7e2afd2c6373f82596dfb3b57d1aa93c175e2dc3a3"

TARANEH_FILES = {
    "added_tokens.json": (34_648, "1b33526d33aaa60d79f78ae8651dae50b730185a"),
    "config.json": (1399, "e8deb52721cff1fd45b6bcd46604782560c6b499"),
    "generation_config.json": (3898, "d9241d612346ee0d4e9f344e10ac51da78d70594"),
    "merges.txt": (493_869, "6038932a2a1f09a66991b1c2adae0d14066fa29e"),
    "model-00001-of-00002.safetensors": (
        4_993_448_880,
        "19cf9ebd66d7307ab04fd766bd7bc706830919a109911f2234809563539d9747",
    ),
    "model-00002-of-00002.safetensors": (
        1_180_663_192,
        "8416ede7e55692f0bf5adb7357f2d8eaee49e08d150120944ea19aafbb552303",
    ),
    "model.safetensors.index.json": (111_598, "c40d652c9b765dc6b1f8a90b16063b93b7b5c888"),
    "normalizer.json": (52_666, "dd6ae819ad738ac1a546e9f9282ef325c33b9ea0"),
    "preprocessor_config.json": (340, "931c77a740890c46365c7ae0c9d350ba3cca908f"),
    "special_tokens_map.json": (2186, "312bc106291bb51bf2cc1648df070bef963a0639"),
    "tokenizer_config.json": (282_843, "06ffdc8308eae6bb7bd1fdd81e94b0a881a539ab"),
    "vocab.json": (1_036_558, "0f3456460629e21d559c6daa23ab6ce3644e8271"),
}
MIZAN_FILES = {
    "chat_template.jinja": (7992, "f210a31e5fa2e912432a30e748ac419f72744893"),
    "config.json": (2688, "6602501da9742efb8ec228772444aa60f84d7f1b"),
    "generation_config.json": (116, "31ec2a53cc9cde720b0a8fbc68b9c4e73ac5a18f"),
    "joint_head.safetensors": (
        64_105_230,
        "92984a101fa9615e0d4b5ea9eb1f77969320f42a43384177b5bbb9afb79f148d",
    ),
    "joint_head_config.json": (116, "d4894d32496fd8bc2c5a666fbce40805d236062e"),
    "joint_schema_model.py": (23_263, "6a3ac5fc030a3f33f7fa860a1271886b64a6606d"),
    "model.safetensors": (
        6_401_062_504,
        "b40b1a58806f4c0eedd5155a2ea4aff6d08a7f3df48976023fdea9dcc3de0124",
    ),
    "processor_config.json": (1325, "a9804dd9789683a33fe72bd98bc0ccb71663afd1"),
    "tokenizer.json": (
        19_989_325,
        "06b9509352d2af50381ab2247e083b80d32d5c0aba91c272ca9ff729b6a0e523",
    ),
    "tokenizer_config.json": (1193, "39b5496ad73687fe750ff56669e71e8a4560f0c5"),
}


@dataclass(frozen=True)
class Assets:
    taraneh: Path
    mizan: Path


def verify_file(path: Path, size: int, expected: str) -> None:
    if not path.is_file() or path.stat().st_size != size:
        raise ValueError(f"missing or wrong-sized pinned file: {path.name}")
    with path.open("rb") as source:
        if len(expected) == 64:
            actual = hashlib.file_digest(source, "sha256").hexdigest()
        else:
            digest = hashlib.sha1(f"blob {size}\0".encode(), usedforsecurity=False)
            actual = hashlib.file_digest(source, lambda: digest).hexdigest()
    if actual != expected:
        raise ValueError(f"incorrect digest for pinned file: {path.name}")


def _verify(
    hub: Path, repo: str, revision: str, files: dict[str, tuple[int, str]], view: Path
) -> Path:
    root = hub / repo
    snapshot = root / "snapshots" / revision
    view.mkdir(mode=0o700)
    for name, (size, digest) in files.items():
        source = snapshot / name
        blob = source.resolve(strict=True)
        global_blob = hub / "blobs" / blob.name[:2] / blob.name
        if blob != source and blob.parent != root / "blobs" and blob != global_blob:
            raise ValueError(f"unexpected cache link for pinned file: {name}")
        verify_file(blob, size, digest)
        (view / name).symlink_to(blob)
    return view


def verify_assets(hub: Path, view: Path) -> Assets:
    hub = hub.resolve(strict=True)
    taraneh = _verify(
        hub,
        "models--areffarhadi--Taraneh-WLarge",
        TARANEH_REVISION,
        TARANEH_FILES,
        view / "taraneh",
    )
    expected_shards = {name for name in TARANEH_FILES if name.endswith(".safetensors")}
    index = json.loads((taraneh / "model.safetensors.index.json").read_text())
    if set(index["weight_map"].values()) != expected_shards:
        raise ValueError("Taraneh index does not match its pinned shards")
    mizan = _verify(hub, "models--Nimruz--Mizan-v3-3B", MIZAN_REVISION, MIZAN_FILES, view / "mizan")
    script = mizan / "joint_schema_model.py"
    verify_file(script, MIZAN_FILES[script.name][0], MIZAN_LOADER_SHA256)
    return Assets(taraneh, mizan)
