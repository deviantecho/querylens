import hashlib
import io
import json
import urllib.request

import pytest

from querylens import __version__, model_download
from querylens.model_download import FILENAME, REPOSITORY, download

PAYLOAD = b"synthetic model weights" * 100
REVISION = "0123456789abcdef"


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False


def fake_urlopen(calls, *, sha256=None, size=None, siblings=None):
    metadata = {
        "sha": REVISION,
        "siblings": siblings
        if siblings is not None
        else [
            {"rfilename": "README.md", "size": 10},
            {
                "rfilename": FILENAME,
                "size": len(PAYLOAD) if size is None else size,
                "lfs": {"sha256": sha256 or hashlib.sha256(PAYLOAD).hexdigest()},
            },
        ],
    }

    def urlopen(target, timeout=None):
        calls.append(target)
        if isinstance(target, urllib.request.Request):
            return FakeResponse(json.dumps(metadata).encode())
        return FakeResponse(PAYLOAD)

    return urlopen


def test_download_verifies_checksum_and_writes_manifest(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen(calls))

    destination = download(tmp_path / "models")

    assert destination == tmp_path / "models" / FILENAME
    assert destination.read_bytes() == PAYLOAD
    assert not destination.with_suffix(".gguf.part").exists()
    manifest = json.loads((tmp_path / "models" / "model-manifest.json").read_text())
    assert manifest["repository"] == REPOSITORY
    assert manifest["revision"] == REVISION
    assert manifest["sha256"] == hashlib.sha256(PAYLOAD).hexdigest()
    assert manifest["bytes"] == len(PAYLOAD)
    metadata_request, download_url = calls
    assert metadata_request.full_url == (
        f"https://huggingface.co/api/models/{REPOSITORY}?blobs=true"
    )
    assert metadata_request.get_header("User-agent") == f"QueryLens-local-setup/{__version__}"
    assert download_url == (
        f"https://huggingface.co/{REPOSITORY}/resolve/{REVISION}/{FILENAME}?download=true"
    )


def test_download_reuses_an_existing_verified_model(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen(calls))
    (tmp_path / FILENAME).write_bytes(PAYLOAD)

    assert download(tmp_path) == tmp_path / FILENAME
    assert len(calls) == 1  # metadata only; the weights are not fetched again


def test_download_rejects_a_checksum_mismatch_and_keeps_the_partial(tmp_path, monkeypatch):
    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen([], sha256="0" * 64))

    with pytest.raises(RuntimeError, match="checksum or size verification failed"):
        download(tmp_path)

    assert not (tmp_path / FILENAME).exists()
    assert (tmp_path / FILENAME).with_suffix(".gguf.part").read_bytes() == PAYLOAD


def test_download_rejects_a_size_mismatch(tmp_path, monkeypatch):
    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen([], size=len(PAYLOAD) + 1))

    with pytest.raises(RuntimeError, match="checksum or size verification failed"):
        download(tmp_path)

    assert not (tmp_path / FILENAME).exists()


def test_download_reports_a_missing_model_file_in_metadata(tmp_path, monkeypatch):
    monkeypatch.setattr(
        urllib.request,
        "urlopen",
        fake_urlopen([], siblings=[{"rfilename": "README.md", "size": 10}]),
    )

    with pytest.raises(RuntimeError, match="was not found"):
        download(tmp_path)


def test_download_module_pins_the_expected_model():
    assert model_download.REPOSITORY == "Qwen/Qwen2.5-Coder-1.5B-Instruct-GGUF"
    assert FILENAME.endswith(".gguf")
