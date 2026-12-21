from susu_model_center.hardware import format_bytes


def test_format_bytes_gigabytes():
    assert format_bytes(1024**3) == "1.0 GB"
