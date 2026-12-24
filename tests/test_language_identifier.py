import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import sys
import types

from logic.language_identifier import (
    normalize_text,
    suggest_language,
    text_is_eligible,
)
import logic.language_identifier as language_identifier


class LanguageIdentifierTests(unittest.TestCase):
    def test_normalization_matches_nfkc_casefold_whitespace(self):
        self.assertEqual(
            normalize_text("\u212b  \tNḒA  \n\u3000"),
            "å nḓa",
        )

    def test_exact_size_thresholds(self):
        fourteen_letters = "A" * 14
        fifteen_letters = "A" * 15
        self.assertFalse(text_is_eligible(fourteen_letters))
        self.assertFalse(text_is_eligible(fifteen_letters))
        self.assertTrue(text_is_eligible("Ndinoida mvura yakachena here"))
        self.assertTrue(text_is_eligible(("a" * 4996) + " b c"))
        self.assertFalse(text_is_eligible(("a" * 4997) + " b c"))

    def test_missing_and_invalid_artifacts_are_uncertain(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.dict("os.environ", {"WASHWIKI_LANGID_MODEL_DIR": directory}, clear=False):
                self.assertEqual(suggest_language("Ndinoida mvura yakachena here"), "uncertain")

    def test_metadata_requires_compatible_schema(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "metadata.json").write_text(
                json.dumps({"schema": "other", "threshold": 0.90}),
                encoding="utf-8",
            )
            with patch.dict("os.environ", {"WASHWIKI_LANGID_MODEL_DIR": directory}, clear=False):
                self.assertEqual(suggest_language("Ndinoida mvura yakachena here"), "uncertain")

    def test_disabled_flag_does_not_load_model(self):
        with patch.dict(
            "os.environ",
            {"WASHWIKI_LANGID_ENABLED": "0", "WASHWIKI_LANGID_MODEL_DIR": "/missing"},
            clear=False,
        ):
            self.assertEqual(suggest_language("Ndinoida mvura yakachena here"), "uncertain")

    def test_threshold_equality_emits_and_below_abstains(self):
        class FakeModel:
            classes_ = ["en", "shona"]

            def predict_proba(self, texts):
                del texts
                return [[0.75, 0.25]]

        class FakeJoblib(types.ModuleType):
            def load(self, path):
                del path
                return FakeModel()

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "metadata.json").write_text(
                json.dumps(
                    {
                        "schema": "washwiki-langid-v1",
                        "threshold": 0.75,
                        "class_order": ["en", "shona"],
                        "model_file": "model.joblib",
                    }
                ),
                encoding="utf-8",
            )
            (root / "model.joblib").write_bytes(b"synthetic")

            fake_joblib = FakeJoblib("joblib")
            with patch.dict("sys.modules", {"joblib": fake_joblib}), patch.dict(
                "os.environ",
                {
                    "WASHWIKI_LANGID_ENABLED": "1",
                    "WASHWIKI_LANGID_MODEL_DIR": directory,
                },
                clear=False,
            ):
                self.assertEqual(
                    suggest_language("Ndinoida mvura yakachena here"),
                    "en",
                )

            language_identifier._CACHE.clear()
            fake_joblib.load = lambda path: (
                type(
                    "BelowModel",
                    (),
                    {
                        "classes_": ["en", "shona"],
                        "predict_proba": lambda self, texts: [[0.74, 0.26]],
                    },
                )
            )()
            with patch.dict("sys.modules", {"joblib": fake_joblib}), patch.dict(
                "os.environ",
                {
                    "WASHWIKI_LANGID_ENABLED": "1",
                    "WASHWIKI_LANGID_MODEL_DIR": directory,
                },
                clear=False,
            ):
                self.assertEqual(
                    suggest_language("Ndinoida mvura yakachena here"),
                    "uncertain",
                )

    def test_inference_exception_is_uncertain(self):
        class BrokenModel:
            classes_ = ["en", "shona"]

            def predict_proba(self, texts):
                del texts
                raise RuntimeError("model input failed")

        fake_joblib = types.ModuleType("joblib")
        fake_joblib.load = lambda path: BrokenModel()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "metadata.json").write_text(
                json.dumps(
                    {
                        "schema": "washwiki-langid-v1",
                        "threshold": 0.75,
                        "class_order": ["en", "shona"],
                        "model_file": "model.joblib",
                    }
                ),
                encoding="utf-8",
            )
            (root / "model.joblib").write_bytes(b"synthetic")
            with patch.dict("sys.modules", {"joblib": fake_joblib}), patch.dict(
                "os.environ",
                {
                    "WASHWIKI_LANGID_ENABLED": "1",
                    "WASHWIKI_LANGID_MODEL_DIR": directory,
                },
                clear=False,
            ):
                self.assertEqual(
                    suggest_language("Ndinoida mvura yakachena here"),
                    "uncertain",
                )
