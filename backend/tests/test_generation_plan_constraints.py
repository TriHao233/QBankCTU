"""Generation matrix must enforce Bloom × question type × primary CLO."""

from __future__ import annotations

import unittest
from unittest.mock import patch

from modules.generation.schemas import QuestionGenerateRequest, QuestionPlanItem
from modules.questions.classification_rules import (
    allowed_bloom_levels,
    bloom_level_from_code,
    ensure_bloom_allowed,
    normalize_question_type,
)


class ClassificationHelpersTests(unittest.TestCase):
    def test_normalize_and_bloom_code(self):
        self.assertEqual(normalize_question_type("trac_nghiem"), "TRAC_NGHIEM")
        self.assertEqual(normalize_question_type("mcq"), "TRAC_NGHIEM")
        self.assertEqual(bloom_level_from_code("4_phan_tich"), 4)
        self.assertEqual(allowed_bloom_levels("trac_nghiem"), [1, 2, 3, 4, 5])
        self.assertEqual(allowed_bloom_levels("dung_sai", bloom_target=2), [1, 2])

    def test_ensure_bloom_rejects_out_of_range(self):
        with self.assertRaises(ValueError):
            ensure_bloom_allowed("dung_sai", 5, None)
        with self.assertRaises(ValueError):
            ensure_bloom_allowed("trac_nghiem", 4, 2)


class QuestionPlanSchemaTests(unittest.TestCase):
    def test_plan_item_rejects_bloom_outside_type_range(self):
        with self.assertRaises(ValueError):
            QuestionPlanItem(
                question_type="ghep_cot",
                bloom_level="3_van_dung",
                num_questions=1,
            )

    def test_request_fills_plan_defaults(self):
        req = QuestionGenerateRequest(
            document_id="507f1f77bcf86cd799439011",
            bloom_level="2_hieu",
            difficulty="trung_binh",
            question_type="trac_nghiem",
            primary_clo_id="clo-root",
            question_plan=[
                QuestionPlanItem(
                    question_type="trac_nghiem",
                    num_questions=2,
                    content_mode="general",
                )
            ],
        )
        item = req.effective_plan()[0]
        self.assertEqual(item.bloom_level.value, "2_hieu")
        self.assertEqual(item.difficulty, "trung_binh")
        self.assertEqual(item.primary_clo_id, "clo-root")


class PlanConstraintTests(unittest.TestCase):
    @patch("modules.generation.plan_constraints.get_document_learning_outcomes")
    def test_requires_primary_clo_and_respects_bloom_target(self, outcomes):
        from modules.generation.plan_constraints import validate_generation_plan_constraints

        outcomes.return_value = [
            {
                "id": "clo-1",
                "clo_code": "CLO1",
                "description": "Nắm khái niệm",
                "clo_type": "KIEN_THUC",
                "status": "HIEU_LUC",
                "bloom_target": 2,
                "is_active": True,
            }
        ]
        req = QuestionGenerateRequest(
            document_id="507f1f77bcf86cd799439011",
            bloom_level="4_phan_tich",
            question_type="trac_nghiem",
            question_plan=[
                QuestionPlanItem(
                    question_type="trac_nghiem",
                    bloom_level="4_phan_tich",
                    num_questions=1,
                    primary_clo_id="clo-1",
                )
            ],
        )
        with self.assertRaises(ValueError):
            validate_generation_plan_constraints(req)

        ok = QuestionGenerateRequest(
            document_id="507f1f77bcf86cd799439011",
            bloom_level="2_hieu",
            question_type="trac_nghiem",
            question_plan=[
                QuestionPlanItem(
                    question_type="trac_nghiem",
                    bloom_level="2_hieu",
                    num_questions=1,
                    primary_clo_id="clo-1",
                )
            ],
        )
        validate_generation_plan_constraints(ok)

    @patch("modules.generation.plan_constraints.get_document_learning_outcomes")
    def test_missing_clo_is_rejected(self, outcomes):
        from modules.generation.plan_constraints import validate_generation_plan_constraints

        outcomes.return_value = [
            {
                "id": "clo-1",
                "clo_code": "CLO1",
                "description": "Nắm khái niệm",
                "clo_type": "KIEN_THUC",
                "status": "HIEU_LUC",
                "bloom_target": 3,
                "is_active": True,
            }
        ]
        req = QuestionGenerateRequest(
            document_id="507f1f77bcf86cd799439011",
            bloom_level="1_nho",
            question_type="trac_nghiem",
            question_plan=[
                QuestionPlanItem(
                    question_type="trac_nghiem",
                    bloom_level="1_nho",
                    num_questions=1,
                )
            ],
        )
        with self.assertRaises(ValueError):
            validate_generation_plan_constraints(req)


if __name__ == "__main__":
    unittest.main()
