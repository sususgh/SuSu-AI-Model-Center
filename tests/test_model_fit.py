from susu_model_center.hardware import evaluate_model_fit

GIB = 1024**3


def test_low_memory_pc_is_limited_to_tiny_models():
    fit = evaluate_model_fit(
        cpu_cores=2,
        total_memory_bytes=2 * GIB,
        available_memory_bytes=700 * 1024**2,
        model_size_bytes=250 * 1024**2,
        available_disk_bytes=60 * GIB,
    )
    assert fit.install_allowed
    assert fit.runtime_recommended


def test_large_model_is_blocked_by_low_ram_even_with_disk_space():
    fit = evaluate_model_fit(
        cpu_cores=2,
        total_memory_bytes=2 * GIB,
        available_memory_bytes=700 * 1024**2,
        model_size_bytes=4 * GIB,
        available_disk_bytes=60 * GIB,
    )
    assert fit.install_allowed
    assert not fit.runtime_recommended
    assert fit.level == "download_only"
    assert any("memory" in reason.lower() for reason in fit.reasons)


def test_model_is_blocked_when_disk_is_insufficient():
    fit = evaluate_model_fit(
        cpu_cores=8,
        total_memory_bytes=16 * GIB,
        available_memory_bytes=12 * GIB,
        model_size_bytes=20 * GIB,
        available_disk_bytes=10 * GIB,
    )
    assert not fit.install_allowed
    assert fit.level == "blocked"


def test_single_core_is_not_recommended():
    fit = evaluate_model_fit(
        cpu_cores=1,
        total_memory_bytes=8 * GIB,
        available_memory_bytes=6 * GIB,
        model_size_bytes=500 * 1024**2,
        available_disk_bytes=60 * GIB,
    )
    assert fit.install_allowed
    assert not fit.runtime_recommended
