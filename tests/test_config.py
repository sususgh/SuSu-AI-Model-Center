from susu_model_center.catalog import default_model


def test_default_model_is_deepseek():
    assert default_model().model_id.startswith("deepseek-ai/")
