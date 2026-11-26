import unittest
from unittest.mock import patch

from valhalla_server.fate_coverage import verify


def native(scores):
    return {"fog_decision": {"decision": "emit"}, "fate_grasp": {
        "candidate_indices": list(range(len(scores))), "candidate_scores": scores, "alg_delta_rel": .1}}


class FateCoverageTests(unittest.TestCase):
    def check(self, supplement_score):
        question = "Which procedure covers calibration?"
        corpus = ["The equipment reference lists a storage plan.", "The field procedure covers calibration."]
        candidates = [{"id": 0, "text": corpus[0], "score": 2.0, "method": "primary"},
                      {"id": 1, "text": corpus[1], "score": supplement_score,
                       "method": "coupled_container_cross_check"}]
        readings = {corpus[0]: native([1.0, 1.1]), corpus[1]: native([1.5, 1.1])}
        with patch("valhalla_server.fate_coverage.candidate_pool", return_value=candidates):
            return verify(question, [question], corpus, lambda _: (native([2.0, supplement_score]), {}),
                          lambda _: readings.__getitem__)

    def test_qualified_field_source_can_complete_after_primary_is_rejected(self):
        result = self.check(1.95)
        self.assertEqual(result["decision"], "answer")
        self.assertEqual(result["sources"], [1])
        self.assertEqual([item["reason"] for item in result["facets"][0]["checks"]],
                         ["facet_signal_not_distinct", "bidirectional_fate_support"])

    def test_weaker_field_source_does_not_bypass_the_native_admission_window(self):
        result = self.check(1.7)
        self.assertEqual(result["decision"], "abstain")
        self.assertEqual(result["sources"], [])
        self.assertEqual(result["facets"][0]["field_supplements"], [])
