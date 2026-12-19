"""Runs the chatbot's conversation tests (test_chatbot.py) with the light models, exactly as online."""
import runpy
import sys
from pathlib import Path

WEB = Path(__file__).resolve().parent
sys.path[:0] = [str(WEB.parent), str(WEB)]
import light_models                                              # noqa: E402
light_models.install()
from chatbot.llm import LocalLLM                                 # noqa: E402
LocalLLM.available = lambda self: False
try:
    runpy.run_path(str(WEB.parent / "test_chatbot.py"), run_name="__main__")
finally:
    assert "xgboost" not in sys.modules
