import json
import pytest
from unittest.mock import patch, MagicMock
import requests
import uploader_service


# ─────────────────────────────────────────────────────────────────────────────
#  check_token
# ─────────────────────────────────────────────────────────────────────────────

def test_check_token_valid():
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    with patch("uploader_service.requests.get", return_value=mock_resp):
        assert uploader_service.check_token("valid_token") is True


def test_check_token_invalid():
    mock_resp = MagicMock()
    mock_resp.status_code = 401
    with patch("uploader_service.requests.get", return_value=mock_resp):
        assert uploader_service.check_token("bad_token") is False


def test_check_token_network_error():
    # check_token ловит requests.RequestException — бросаем именно его
    with patch("uploader_service.requests.get",
               side_effect=requests.RequestException("no internet")):
        assert uploader_service.check_token("any") is False


# ─────────────────────────────────────────────────────────────────────────────
#  read_mapping_info
# ─────────────────────────────────────────────────────────────────────────────

def test_read_mapping_info_missing_file(tmp_path):
    result = uploader_service.read_mapping_info(str(tmp_path / "mapping.json"))
    assert result is None


def test_read_mapping_info_valid(tmp_path):
    data = {
        "meta": {
            "yandex_folder": "clock_images",
            "uploaded_at":   "2025-01-01 12:00:00",
            "total_files":   10,
        },
        "files": {f"img_{i}.jpg": f"https://ya.ru/{i}" for i in range(7)},
    }
    f = tmp_path / "mapping.json"
    f.write_text(json.dumps(data), encoding="utf-8")

    result = uploader_service.read_mapping_info(str(f))
    assert result["total_files"]    == 10
    assert result["uploaded_count"] == 7
    assert result["yandex_folder"]  == "clock_images"


# ─────────────────────────────────────────────────────────────────────────────
#  get_files_to_upload
#  Сигнатура: get_files_to_upload(input_dir, mapping_file) -> tuple
#  Возвращает: (files, files_to_upload, mapping, result, mapping_existed)
# ─────────────────────────────────────────────────────────────────────────────

def test_get_files_skips_non_images(tmp_path):
    (tmp_path / "photo.jpg").write_bytes(b"")
    (tmp_path / "readme.txt").write_bytes(b"")
    (tmp_path / "data.xlsx").write_bytes(b"")

    mapping_file = str(tmp_path / "mapping.json")  # не существует — начинаем с нуля
    files, files_to_upload, mapping, result, mapping_existed = \
        uploader_service.get_files_to_upload(str(tmp_path), mapping_file)

    assert files            == ["photo.jpg"]
    assert files_to_upload  == ["photo.jpg"]
    assert mapping_existed  is False


def test_get_files_skips_already_uploaded(tmp_path):
    (tmp_path / "a.jpg").write_bytes(b"")
    (tmp_path / "b.jpg").write_bytes(b"")

    # Создаём маппинг где a.jpg уже загружен
    mapping_data = {
        "meta": {
            "yandex_folder":  "clock_images",
            "uploaded_at":    "2025-01-01 12:00",
            "total_files":    2,
            "uploaded_files": 1,
        },
        "files": {"a.jpg": "https://ya.ru/a"},
    }
    mapping_file = tmp_path / "mapping.json"
    mapping_file.write_text(json.dumps(mapping_data), encoding="utf-8")

    files, files_to_upload, mapping, result, mapping_existed = \
        uploader_service.get_files_to_upload(str(tmp_path), str(mapping_file))

    assert "a.jpg" in files
    assert "b.jpg" in files
    assert files_to_upload  == ["b.jpg"]   # только незагруженный
    assert "a.jpg" in mapping              # маппинг подхвачен
    assert mapping_existed  is True
