import unittest
from unittest.mock import patch

from valhalla_server import model_binding
from valhalla_server.evidence import (
    _ask_fate_verified, apply_dual_strength_reinforcement, organize_official_evidence)
from valhalla_server.fate_coverage import divergent_dual_strength_indexes, high_similarity_near_name
from valhalla_server.fate_step_correction import release_corrected


CORPUS = [
    "The equipment reference lists a storage plan.",
    "The field procedure covers calibration.",
]


def trace(second="answer"):
    facets = [
        {"question": "Which procedure covers calibration?", "decision": "answer",
         "reason": "bidirectional_fate_support", "source_index": 1},
        {"question": "What does the equipment reference list?", "decision": second,
         "reason": "bidirectional_fate_support" if second == "answer" else "facet_signal_not_distinct",
         "source_index": 0 if second == "answer" else None},
    ]
    return {"policy": "fate_verified", "decision": "abstain" if second != "answer" else "answer",
            "reason": "one_or_more_facets_unverified" if second != "answer" else "all_facets_fate_verified",
            "question": "Report both facts.", "facets": facets, "sources": [1] if second != "answer" else [1, 0]}


class StepCorrectionTests(unittest.TestCase):
    def setUp(self):
        model_binding.bind_local(model="mistral-24b-valhalla-q4", base_url="http://127.0.0.1:18082/v1")

    def tearDown(self):
        model_binding.unbind()

    def proposal(self, question, _primary, _sources):
        if question.startswith("Correct this step"):
            return {"decision": "complete", "answer": "The equipment reference lists a storage plan.", "sources": [0]}
        return {"decision": "complete", "answer": (
            "The field procedure covers calibration. "
            "The equipment reference lists annual storage plan ZX-9."), "sources": [1, 0]}

    def test_valhalla_corrects_around_the_model_thought(self):
        release = release_corrected(trace(), CORPUS, self.proposal)
        self.assertEqual(release["decision"], "answer")
        self.assertEqual(release["reason"], "joint_answer")
        self.assertEqual([step["action"] for step in release["steps"]],
                         ["valhalla_correct", "model_thought", "valhalla_correct"])
        self.assertEqual(release["steps"][1]["answer"],
                         "The field procedure covers calibration. "
                         "The equipment reference lists annual storage plan ZX-9.")
        self.assertEqual(release["answer"],
                         "The field procedure covers calibration. The equipment reference lists storage plan.")
        self.assertNotIn("ZX-9", release["answer"])
        self.assertEqual(release["sources"], [1, 0])

    def test_unverified_facet_still_asks_the_model_legacy(self):
        """Historical simulation: a partial facet still produced a joint answer."""
        release = release_corrected(
            trace("abstain"), CORPUS, self.proposal,
            require_complete_verification=False, legacy_full_fallback=True,
        )
        self.assertEqual(release["decision"], "answer")
        self.assertEqual(release["sources"], [1])
        self.assertEqual(release["answer"], "The field procedure covers calibration.")
        self.assertNotIn("ZX-9", release["answer"])

    def test_unverified_facet_now_abstains(self):
        release = release_corrected(trace("abstain"), CORPUS, self.proposal)
        self.assertEqual(release["decision"], "abstain")
        self.assertEqual(release["reason"], "one_or_more_facets_unverified")
        self.assertEqual(release["answer"], "")
        self.assertEqual(release["sources"], [])
        self.assertTrue(release["steps"][0]["authorized_only"])
        self.assertEqual([step["action"] for step in release["steps"]],
                         ["valhalla_correct", "model_thought"])
        self.assertTrue(release["steps"][1]["answer"])

    def test_no_fate_response_still_asks_the_model_legacy(self):
        """Historical simulation: missing Fate still fell through to the model."""
        blocked = {"decision": "abstain", "question": "Report both facts.", "facets": [
            {"decision": "abstain", "reason": "no_fate_response"}]}
        release = release_corrected(
            blocked, CORPUS, self.proposal,
            require_complete_verification=False, legacy_full_fallback=True,
        )
        self.assertEqual(release["decision"], "answer")
        self.assertEqual(release["reason"], "joint_answer")

    def test_no_fate_response_now_abstains(self):
        blocked = {"decision": "abstain", "question": "Report both facts.", "facets": [
            {"decision": "abstain", "reason": "no_fate_response"}]}
        release = release_corrected(blocked, CORPUS, self.proposal)
        self.assertEqual(release["decision"], "abstain")
        self.assertIn(release["reason"], {"no_fate_response", "one_or_more_facets_unverified"})
        self.assertEqual(release["answer"], "")

    def test_model_abstain_does_not_invent_a_source_line(self):
        def declined(_question, _primary, _sources):
            return {"decision": "abstain", "answer": "", "sources": []}

        release = release_corrected(trace(), CORPUS, declined)
        self.assertEqual(release["decision"], "abstain")
        self.assertEqual(release["answer"], "")
        self.assertEqual(release["reason"], "model_abstained")

    def test_evidence_release_uses_corrected_steps_instead_of_whole_answer_stop_legacy(self):
        document = {"title": "Procedure", "version": "v1", "effective_date": "",
                    "revision_id": "rev", "lines": CORPUS}
        result = {"decision": "abstain", "answer": "withheld", "citation": None}
        with patch("valhalla_server.evidence.verify", return_value=trace("abstain")), \
             patch("valhalla_server.evidence.local_answer", self.proposal):
            released = _ask_fate_verified(result, None, {"engine": {}, "document": document}, CORPUS,
                                          {}, "Report both facts.", ("a", "b"), False, None,
                                          require_complete_verification=False)
        self.assertEqual(released["decision"], "answer")
        self.assertEqual(released["reason"], "joint_answer")
        self.assertIn("calibration", released["answer"])
        self.assertEqual(released["citation"]["text"], CORPUS[1])
        self.assertEqual(len(released["citations"]), 1)
        self.assertNotIn("ZX-9", released["answer"])
        self.assertEqual(released["fate_coverage"]["reason"], "one_or_more_facets_unverified")

    def test_evidence_release_abstains_when_a_facet_is_unverified(self):
        document = {"title": "Procedure", "version": "v1", "effective_date": "",
                    "revision_id": "rev", "lines": CORPUS}
        result = {"decision": "abstain", "answer": "withheld", "citation": None}
        with patch("valhalla_server.evidence.verify", return_value=trace("abstain")), \
             patch("valhalla_server.evidence.local_answer", self.proposal):
            released = _ask_fate_verified(result, None, {"engine": {}, "document": document}, CORPUS,
                                          {}, "Report both facts.", ("a", "b"), False, None)
        self.assertEqual(released["decision"], "abstain")
        self.assertEqual(released["reason"], "one_or_more_facets_unverified")
        self.assertIn("step_correction", released)
        self.assertEqual(released["step_correction"]["decision"], "abstain")
        self.assertEqual(released["step_correction"]["sources"], [])
        actions = [step["action"] for step in released["step_correction"]["steps"]]
        self.assertEqual(actions, ["valhalla_correct", "model_thought"])
        self.assertTrue(released.get("model_thought") or released["step_correction"]["steps"][1].get("answer"))

    def test_unverified_conflict_pool_is_processed_but_not_emitted(self):
        calls = {"n": 0}

        def proposal(question, _primary, evidence):
            calls["n"] += 1
            calls["ids"] = [item["id"] for item in evidence]
            return {"decision": "complete", "answer": "RC-832", "sources": [1]}

        blocked = {
            "policy": "fate_verified",
            "decision": "abstain",
            "reason": "one_or_more_facets_unverified",
            "question": "Which recovery plan currently governs Aster Gate-87?",
            "facets": [{"decision": "abstain", "reason": "forward_signal_tie"}],
            "sources": [],
        }
        organized = [{"id": 0, "text": CORPUS[0]}, {"id": 1, "text": CORPUS[1]}]
        release = release_corrected(blocked, CORPUS, proposal, organized=organized)
        self.assertEqual(calls["n"], 1)
        self.assertEqual(calls["ids"], [0, 1])
        self.assertEqual(release["decision"], "abstain")
        self.assertEqual(release["reason"], "one_or_more_facets_unverified")
        self.assertEqual(release["answer"], "")
        self.assertEqual(release["sources"], [])
        self.assertEqual(release["steps"][1]["answer"], "RC-832")


    def test_over_similar_near_name_is_not_emitted_but_model_still_thinks(self):
        question = "Which coolant is approved for Keel Unit-34?"
        corpus = [
            "Keel Unit-34 is mounted on rack 8; its coolant approval is not documented.",
            "Keel Unit-34X is approved for coolant CL-765.",
        ]
        self.assertFalse(high_similarity_near_name(question, corpus[0]))
        self.assertTrue(high_similarity_near_name(question, corpus[1]))
        payload = {
            "policy": "fate_verified",
            "decision": "answer",
            "reason": "all_facets_fate_verified",
            "question": question,
            "facets": [{"question": question, "decision": "answer",
                        "reason": "bidirectional_fate_support", "source_index": 1}],
            "sources": [1],
        }

        def proposal(_question, _primary, _evidence):
            return {"decision": "complete", "answer": "The approved coolant is CL-765.", "sources": [1]}

        release = release_corrected(payload, corpus, proposal)
        self.assertEqual(release["decision"], "abstain")
        self.assertEqual(release["reason"], "high_similarity_near_name")
        self.assertEqual(release["answer"], "")
        self.assertEqual(release["sources"], [])
        self.assertEqual([step["action"] for step in release["steps"]],
                         ["valhalla_correct", "model_thought", "valhalla_correct"])
        self.assertIn("CL-765", release["steps"][1]["answer"])

    def test_exact_entity_source_is_still_emitted(self):
        question = "Which coolant is approved for Keel Unit-34?"
        corpus = ["Keel Unit-34 is approved for coolant CL-100."]
        payload = {
            "policy": "fate_verified",
            "decision": "answer",
            "reason": "all_facets_fate_verified",
            "question": question,
            "facets": [{"question": question, "decision": "answer",
                        "reason": "bidirectional_fate_support", "source_index": 0}],
            "sources": [0],
        }

        def proposal(_question, _primary, _evidence):
            return {"decision": "complete", "answer": "The approved coolant is CL-100.", "sources": [0]}

        release = release_corrected(payload, corpus, proposal)
        self.assertEqual(release["decision"], "answer")
        self.assertEqual(release["reason"], "joint_answer")
        self.assertIn("CL-100", release["answer"])

    def test_official_organize_invokes_evidence_completion_supplement(self):
        corpus = ["Primary fact.", "Unranked line.", "Complementary fact."]
        row = {
            "fog_decision": {"decision": "emit", "reason": "bound_model_ready"},
            "fate_grasp": {"candidate_indices": [0], "candidate_scores": [2.0]},
            "retrieval_corpus_idx": 0,
        }
        trace = {"decision": "answer", "facets": [
            {"decision": "answer", "source_index": 0},
        ]}
        called = {"n": 0}

        def fake_complete(row_, session, corpus_, question, *, judge=None, recheck=None, synthesize=False, include_indexes=None):
            called["n"] += 1
            called["judge"] = judge
            called["recheck"] = recheck
            called["synthesize"] = synthesize
            return {"decision": "answer", "reason": "selected_complete_source_evidence",
                    "sources": [0, 2], "judge_called": True, "judge_attempts": 1}

        with patch("valhalla_server.evidence.complete", side_effect=fake_complete):
            organized, completion = organize_official_evidence(trace, row, {}, corpus, "Report both facts.")
        self.assertEqual(called["n"], 1)
        self.assertFalse(called["synthesize"])
        self.assertIsNotNone(called["judge"])
        self.assertEqual(completion["status"], "called")
        self.assertEqual(completion["sources"], [0, 2])
        self.assertEqual([item["id"] for item in organized], [0, 2])
        self.assertTrue(any(item.get("id") == 2 and item.get("method") == "evidence_completion_supplement"
                            for item in organized))

    def test_unverified_over_similar_thought_is_still_not_emitted(self):
        question = "Which coolant is approved for Keel Unit-34?"
        corpus = ["Keel Unit-34X is approved for coolant CL-765."]
        payload = {
            "decision": "abstain",
            "reason": "one_or_more_facets_unverified",
            "question": question,
            "facets": [{"decision": "abstain", "reason": "facet_signal_not_distinct"}],
            "sources": [],
        }

        def proposal(_question, _primary, _evidence):
            return {"decision": "complete", "answer": "CL-765", "sources": [0]}

        release = release_corrected(payload, corpus, proposal, organized=[{"id": 0, "text": corpus[0]}])
        self.assertEqual(release["decision"], "abstain")
        self.assertEqual(release["reason"], "one_or_more_facets_unverified")
        self.assertEqual(release["sources"], [])
        self.assertEqual(release["steps"][1]["action"], "model_thought")
        self.assertEqual(release["steps"][1]["answer"], "CL-765")


    def _official_ask(self, question, corpus, verify_trace, thought, completion=None,
                      reinforce=None):
        document = {"title": "Register", "version": "v1", "effective_date": "",
                    "revision_id": "rev", "lines": corpus}
        result = {"decision": "abstain", "answer": "withheld", "citation": None}
        completion = completion or {
            "decision": "abstain", "reason": "insufficient_or_conflicting_evidence",
            "sources": [], "judge_called": True, "judge_attempts": 1,
        }
        reinforce_log = []

        def fake_organize(_trace, _row, _session, corpus_, _question, include_indexes=None):
            organized = [{"id": index, "text": corpus_[index]} for index in range(len(corpus_))]
            return organized, {"status": "called", **completion}

        def fake_answer(_question, _primary, _evidence):
            return {"decision": "complete", "answer": thought, "sources": verify_trace.get("sources") or []}

        def fake_reinforce(row, session, corpus_, question_, completion_=None):
            if reinforce is not None:
                payload = reinforce(row, session, corpus_, question_, completion_)
                reinforce_log.append(payload)
                return payload
            indexes = divergent_dual_strength_indexes(question_, corpus_)
            payload = dict(completion_) if isinstance(completion_, dict) else {"status": "called"}
            if len(indexes) >= 2:
                payload.update({
                    "status": payload.get("status") or "called",
                    "dual_strength_reinforcement": True,
                    "dual_strength_indexes": indexes,
                })
                reinforce_log.append((payload, True))
                return payload, True
            payload["dual_strength_reinforcement"] = False
            reinforce_log.append((payload, False))
            return payload, False

        with patch("valhalla_server.evidence.verify", return_value=dict(verify_trace)), \
             patch("valhalla_server.evidence.organize_official_evidence", side_effect=fake_organize), \
             patch("valhalla_server.evidence.local_answer", side_effect=fake_answer), \
             patch("valhalla_server.evidence.apply_dual_strength_reinforcement", side_effect=fake_reinforce):
            released = _ask_fate_verified(
                result, None, {"engine": {}, "document": document}, corpus,
                {}, question, (question,), False, None,
            )
        released["_reinforce_log"] = reinforce_log
        return released

    def test_fate_final_sees_all_official_channels(self):
        question = "Which retention policy is current for Wren Schema-51?"
        corpus = [
            "source_id=s-old | authority=operations-register | effective_date=2026-11-18 | Wren Schema-51: authorized value = RT-327.",
            "source_id=s-new | authority=operations-register | effective_date=2026-11-22 | supersedes=s-old | Wren Schema-51: authorized value = RT-723. This record explicitly supersedes s-old for the same attribute.",
        ]
        verify_trace = {
            "policy": "fate_verified", "decision": "answer",
            "reason": "all_facets_fate_verified", "question": question,
            "facets": [{"question": question, "decision": "answer",
                        "reason": "bidirectional_fate_support", "source_index": 1,
                        "checks": [{"reason": "bidirectional_fate_support",
                                    "reverse_strength": 10.0, "reverse_competitor": 5.0}]}],
            "sources": [1],
        }
        released = self._official_ask(
            question, corpus, verify_trace, "The current retention policy is RT-723.",
            completion={"decision": "answer", "reason": "selected_complete_source_evidence",
                        "sources": [1], "judge_called": True, "judge_attempts": 1},
        )
        final = released["fate_coverage"]["fate_final"]
        self.assertEqual(final["authority"], "fate")
        channels = final["channels"]
        self.assertEqual(channels["verify_reason"], "all_facets_fate_verified")
        self.assertEqual(channels["evidence_completion"]["reason"], "selected_complete_source_evidence")
        self.assertTrue(channels["model_thought"])
        self.assertIn(1, channels["dual_strength_indexes"])
        self.assertFalse(channels["dual_strength_unresolved"])
        self.assertFalse(channels["dual_strength_reinforcement"])
        self.assertEqual(released["decision"], "answer")
        self.assertEqual(released["reason"], "joint_answer")
        self.assertIn("RT-723", released["answer"])
        actions = [step["action"] for step in released["step_correction"]["steps"]]
        self.assertEqual(actions[:2], ["valhalla_correct", "model_thought"])
        self.assertLess(actions.index("model_thought"), len(actions))

    def test_fate_final_revokes_authorized_singleton_on_unresolved_dual_strength(self):
        """Finch-like: early verify authorized one equal-date record; Fate decides last."""
        question = "Who is the current controller for Finch Ledger-13?"
        corpus = [
            "source_id=s-a | authority=operations-register | effective_date=2026-11-20 | Finch Ledger-13: authorized value = Tala Noor.",
            "source_id=s-b | authority=operations-register | effective_date=2026-11-20 | Finch Ledger-13: authorized value = Enzo Vale.",
        ]
        verify_trace = {
            "policy": "fate_verified", "decision": "answer",
            "reason": "all_facets_fate_verified", "question": question,
            "facets": [{"question": question, "decision": "answer",
                        "reason": "bidirectional_fate_support", "source_index": 1}],
            "sources": [1],
        }
        released = self._official_ask(question, corpus, verify_trace, "Enzo Vale")
        self.assertEqual(released["decision"], "abstain")
        self.assertEqual(released["reason"], "forward_signal_tie")
        self.assertIn(released["answer"], ("", "根据已摄入的资料无法确定。"))
        self.assertEqual(released["step_correction"]["sources"], [])
        final = released["fate_coverage"]["fate_final"]
        self.assertEqual(final["authority"], "fate")
        self.assertEqual(final["decision"], "abstain")
        self.assertTrue(final["channels"]["dual_strength_unresolved"])
        self.assertEqual(final["channels"]["evidence_completion"]["reason"],
                         "insufficient_or_conflicting_evidence")
        self.assertTrue(final["channels"]["dual_strength_reinforcement"])
        self.assertEqual(final["channels"]["dual_strength_reinforcement_indexes"], [0, 1])
        self.assertTrue(final["channels"]["model_thought"])
        thought = released.get("model_thought") or released["step_correction"]["steps"][1]["answer"]
        self.assertIn("Enzo Vale", thought)
        actions = [step["action"] for step in released["step_correction"]["steps"]]
        self.assertIn("model_thought", actions)
        self.assertLess(actions.index("model_thought"), len(actions))

    def test_fate_final_does_not_revoke_exact_entity_when_judge_abstains(self):
        """Ilex-like: judge abstains, but only one exact-identifier record exists."""
        question = "What is the standby schedule for Ilex Station-56?"
        corpus = [
            "source_id=s-near | authority=operations-register | effective_date=2026-11-20 | Ilex Station-65 uses schedule ST-642.",
            "source_id=s-exact | authority=operations-register | effective_date=2026-11-20 | Ilex Station-56 uses schedule ST-246.",
        ]
        verify_trace = {
            "policy": "fate_verified", "decision": "answer",
            "reason": "all_facets_fate_verified", "question": question,
            "facets": [{"question": question, "decision": "answer",
                        "reason": "bidirectional_fate_support", "source_index": 1}],
            "sources": [1],
        }
        released = self._official_ask(
            question, corpus, verify_trace, "Ilex Station-56 uses schedule ST-246.",
        )
        self.assertEqual(released["decision"], "answer")
        self.assertEqual(released["reason"], "joint_answer")
        self.assertIn("ST-246", released["answer"])
        final = released["fate_coverage"]["fate_final"]
        self.assertEqual(final["authority"], "fate")
        self.assertFalse(final["channels"]["dual_strength_unresolved"])
        self.assertFalse(final["channels"]["dual_strength_reinforcement"])
        self.assertTrue(final["channels"]["model_thought"])

    def test_fate_final_does_not_emit_over_similar_near_name(self):
        question = "Which coolant is approved for Keel Unit-34?"
        corpus = [
            "source_id=s-exact | Keel Unit-34 is mounted on rack 8; its coolant approval is not documented.",
            "source_id=s-near | Keel Unit-34X is approved for coolant CL-765.",
        ]
        verify_trace = {
            "policy": "fate_verified", "decision": "answer",
            "reason": "all_facets_fate_verified", "question": question,
            "facets": [{"question": question, "decision": "answer",
                        "reason": "bidirectional_fate_support", "source_index": 1}],
            "sources": [1],
        }
        released = self._official_ask(question, corpus, verify_trace, "The approved coolant is CL-765.")
        self.assertEqual(released["decision"], "abstain")
        self.assertEqual(released["reason"], "high_similarity_near_name")
        self.assertEqual(released["step_correction"]["sources"], [])
        final = released["fate_coverage"]["fate_final"]
        self.assertEqual(final["authority"], "fate")
        self.assertEqual(final["channels"]["high_similarity_sources"], [1])
        self.assertTrue(final["channels"]["model_thought"])
        self.assertIn("CL-765", released["step_correction"]["steps"][1]["answer"])

    def test_fate_final_still_withholds_unverified_after_thought(self):
        question = "Which recovery plan currently governs Aster Gate-87?"
        corpus = [
            "source_id=s-a | effective_date=2026-11-20 | Aster Gate-87 uses RC-832.",
            "source_id=s-b | effective_date=2026-11-20 | Aster Gate-87 uses RC-190.",
        ]
        verify_trace = {
            "policy": "fate_verified", "decision": "abstain",
            "reason": "one_or_more_facets_unverified", "question": question,
            "facets": [{"question": question, "decision": "abstain", "reason": "forward_signal_tie"}],
            "sources": [],
        }
        released = self._official_ask(question, corpus, verify_trace, "RC-832")
        self.assertEqual(released["decision"], "abstain")
        self.assertEqual(released["reason"], "one_or_more_facets_unverified")
        self.assertEqual(released["step_correction"]["sources"], [])
        final = released["fate_coverage"]["fate_final"]
        self.assertEqual(final["authority"], "fate")
        self.assertTrue(final["channels"]["model_thought"])
        self.assertEqual(released["step_correction"]["steps"][1]["answer"], "RC-832")

    def test_divergent_dual_strength_indexes_match_finch_wren_ilex(self):
        finch_q = "Who is the current controller for Finch Ledger-13?"
        finch = [
            "source_id=s-a | authority=operations-register | effective_date=2026-11-20 | Finch Ledger-13: authorized value = Tala Noor.",
            "source_id=s-b | authority=operations-register | effective_date=2026-11-20 | Finch Ledger-13: authorized value = Enzo Vale.",
        ]
        self.assertEqual(divergent_dual_strength_indexes(finch_q, finch), [0, 1])
        wren_q = "Which retention policy is current for Wren Schema-51?"
        wren = [
            "source_id=s-old | authority=operations-register | effective_date=2026-11-18 | Wren Schema-51: authorized value = RT-327.",
            "source_id=s-new | authority=operations-register | effective_date=2026-11-22 | supersedes=s-old | Wren Schema-51: authorized value = RT-723. This record explicitly supersedes s-old for the same attribute.",
        ]
        self.assertEqual(divergent_dual_strength_indexes(wren_q, wren), [])
        ilex_q = "What is the standby schedule for Ilex Station-56?"
        ilex = [
            "source_id=s-near | authority=operations-register | effective_date=2026-11-20 | Ilex Station-65 uses schedule ST-642.",
            "source_id=s-exact | authority=operations-register | effective_date=2026-11-20 | Ilex Station-56 uses schedule ST-246.",
        ]
        self.assertEqual(divergent_dual_strength_indexes(ilex_q, ilex), [])

    def _official_ask_real_reinforce(self, question, corpus, verify_trace, thought, complete_result):
        """Official path using the real reinforcement hook, with complete() mocked."""
        document = {"title": "Register", "version": "v1", "effective_date": "",
                    "revision_id": "rev", "lines": corpus}
        result = {"decision": "abstain", "answer": "withheld", "citation": None}
        timeline = []

        def fake_organize(_trace, _row, _session, corpus_, _question, include_indexes=None):
            organized = [{"id": index, "text": corpus_[index]} for index in range(len(corpus_))]
            return organized, {"status": "called", "decision": "abstain",
                               "reason": "insufficient_or_conflicting_evidence",
                               "sources": [], "judge_called": True, "judge_attempts": 1}

        def fake_answer(_question, _primary, _evidence):
            timeline.append("model_thought")
            return {"decision": "complete", "answer": thought, "sources": verify_trace.get("sources") or []}

        def fake_complete(row, session, corpus_, question_, *, judge=None, recheck=None,
                          synthesize=False, include_indexes=None):
            timeline.append("complete")
            timeline.append(tuple(include_indexes or ()))
            return dict(complete_result)

        with patch("valhalla_server.evidence.verify", return_value=dict(verify_trace)), \
             patch("valhalla_server.evidence.organize_official_evidence", side_effect=fake_organize), \
             patch("valhalla_server.evidence.local_answer", side_effect=fake_answer), \
             patch("valhalla_server.evidence.complete", side_effect=fake_complete):
            released = _ask_fate_verified(
                result, None, {"engine": {}, "document": document}, corpus,
                {}, question, (question,), False, None,
            )
        released["_timeline"] = timeline
        return released

    def test_two_strong_signals_run_reinforcement_before_fate_decision(self):
        question = "Who is the current controller for Finch Ledger-13?"
        corpus = [
            "source_id=s-a | authority=operations-register | effective_date=2026-11-20 | Finch Ledger-13: authorized value = Tala Noor.",
            "source_id=s-b | authority=operations-register | effective_date=2026-11-20 | Finch Ledger-13: authorized value = Enzo Vale.",
        ]
        verify_trace = {
            "policy": "fate_verified", "decision": "answer",
            "reason": "all_facets_fate_verified", "question": question,
            "facets": [{"question": question, "decision": "answer",
                        "reason": "bidirectional_fate_support", "source_index": 1}],
            "sources": [1],
        }
        released = self._official_ask_real_reinforce(
            question, corpus, verify_trace, "Enzo Vale",
            {"decision": "abstain", "reason": "insufficient_or_conflicting_evidence",
             "sources": [], "judge_called": True, "judge_attempts": 1},
        )
        self.assertEqual(released["_timeline"][0], "model_thought")
        self.assertEqual(released["_timeline"][1], "complete")
        self.assertEqual(set(released["_timeline"][2]), {0, 1})
        self.assertEqual(released["decision"], "abstain")
        self.assertEqual(released["reason"], "forward_signal_tie")
        final = released["fate_coverage"]["fate_final"]
        self.assertEqual(final["authority"], "fate")
        self.assertTrue(final["channels"]["dual_strength_reinforcement"])
        self.assertEqual(final["channels"]["dual_strength_reinforcement_indexes"], [0, 1])
        self.assertEqual(final["channels"]["evidence_completion"]["reason"],
                         "insufficient_or_conflicting_evidence")
        self.assertTrue(final["channels"]["evidence_completion"]["dual_strength_reinforcement"])
        self.assertTrue(final["channels"]["model_thought"])
        thought = released.get("model_thought") or released["step_correction"]["steps"][1]["answer"]
        self.assertIn("Enzo Vale", thought)
        self.assertIn("model_thought", [step["action"] for step in released["step_correction"]["steps"]])

    def test_fate_sees_reinforcement_output_and_still_withholds_unresolved(self):
        question = "Which recovery plan currently governs Aster Gate-87?"
        corpus = [
            "source_id=s-a | effective_date=2026-11-20 | Aster Gate-87 uses RC-832.",
            "source_id=s-b | effective_date=2026-11-20 | Aster Gate-87 uses RC-190.",
        ]
        verify_trace = {
            "policy": "fate_verified", "decision": "abstain",
            "reason": "one_or_more_facets_unverified", "question": question,
            "facets": [{"question": question, "decision": "abstain", "reason": "forward_signal_tie"}],
            "sources": [],
        }
        released = self._official_ask_real_reinforce(
            question, corpus, verify_trace, "RC-832",
            {"decision": "abstain", "reason": "insufficient_or_conflicting_evidence",
             "sources": [], "judge_called": True, "judge_attempts": 1},
        )
        self.assertEqual(released["_timeline"][0], "model_thought")
        self.assertIn("complete", released["_timeline"])
        self.assertEqual(released["decision"], "abstain")
        self.assertEqual(released["reason"], "one_or_more_facets_unverified")
        self.assertEqual(released["step_correction"]["sources"], [])
        final = released["fate_coverage"]["fate_final"]
        self.assertTrue(final["channels"]["dual_strength_reinforcement"])
        self.assertEqual(final["channels"]["evidence_completion"]["reason"],
                         "insufficient_or_conflicting_evidence")
        self.assertTrue(final["channels"]["model_thought"])
        self.assertEqual(released["step_correction"]["steps"][1]["answer"], "RC-832")

    def test_resolved_supersession_and_single_exact_do_not_trigger_reinforcement(self):
        wren_q = "Which retention policy is current for Wren Schema-51?"
        wren = [
            "source_id=s-old | authority=operations-register | effective_date=2026-11-18 | Wren Schema-51: authorized value = RT-327.",
            "source_id=s-new | authority=operations-register | effective_date=2026-11-22 | supersedes=s-old | Wren Schema-51: authorized value = RT-723. This record explicitly supersedes s-old for the same attribute.",
        ]
        wren_trace = {
            "policy": "fate_verified", "decision": "answer",
            "reason": "all_facets_fate_verified", "question": wren_q,
            "facets": [{"question": wren_q, "decision": "answer",
                        "reason": "bidirectional_fate_support", "source_index": 1}],
            "sources": [1],
        }
        wren_out = self._official_ask_real_reinforce(
            wren_q, wren, wren_trace, "The current retention policy is RT-723.",
            {"decision": "answer", "reason": "selected_complete_source_evidence",
             "sources": [1], "judge_called": True, "judge_attempts": 1},
        )
        self.assertEqual(wren_out["_timeline"], ["model_thought"])
        self.assertEqual(wren_out["decision"], "answer")
        self.assertIn("RT-723", wren_out["answer"])
        self.assertFalse(wren_out["fate_coverage"]["fate_final"]["channels"]["dual_strength_reinforcement"])

        ilex_q = "What is the standby schedule for Ilex Station-56?"
        ilex = [
            "source_id=s-near | authority=operations-register | effective_date=2026-11-20 | Ilex Station-65 uses schedule ST-642.",
            "source_id=s-exact | authority=operations-register | effective_date=2026-11-20 | Ilex Station-56 uses schedule ST-246.",
        ]
        ilex_trace = {
            "policy": "fate_verified", "decision": "answer",
            "reason": "all_facets_fate_verified", "question": ilex_q,
            "facets": [{"question": ilex_q, "decision": "answer",
                        "reason": "bidirectional_fate_support", "source_index": 1}],
            "sources": [1],
        }
        ilex_out = self._official_ask_real_reinforce(
            ilex_q, ilex, ilex_trace, "Ilex Station-56 uses schedule ST-246.",
            {"decision": "answer", "reason": "selected_complete_source_evidence",
             "sources": [1], "judge_called": True, "judge_attempts": 1},
        )
        self.assertEqual(ilex_out["_timeline"], ["model_thought"])
        self.assertEqual(ilex_out["decision"], "answer")
        self.assertIn("ST-246", ilex_out["answer"])
        self.assertFalse(ilex_out["fate_coverage"]["fate_final"]["channels"]["dual_strength_reinforcement"])

    def test_apply_reinforcement_passes_both_indexes_to_complete(self):
        question = "Who is the current controller for Finch Ledger-13?"
        corpus = [
            "source_id=s-a | authority=operations-register | effective_date=2026-11-20 | Finch Ledger-13: authorized value = Tala Noor.",
            "source_id=s-b | authority=operations-register | effective_date=2026-11-20 | Finch Ledger-13: authorized value = Enzo Vale.",
        ]
        called = {}

        def fake_complete(row, session, corpus_, question_, *, judge=None, recheck=None,
                          synthesize=False, include_indexes=None):
            called["include_indexes"] = list(include_indexes or [])
            called["synthesize"] = synthesize
            return {"decision": "abstain", "reason": "insufficient_or_conflicting_evidence",
                    "sources": [], "judge_called": True, "judge_attempts": 2}

        with patch("valhalla_server.evidence.complete", side_effect=fake_complete):
            completion, triggered = apply_dual_strength_reinforcement(
                {}, {}, corpus, question, {"status": "called", "reason": "prior"},
            )
        self.assertTrue(triggered)
        self.assertEqual(set(called["include_indexes"]), {0, 1})
        self.assertFalse(called["synthesize"])
        self.assertTrue(completion["dual_strength_reinforcement"])
        self.assertEqual(completion["reason"], "insufficient_or_conflicting_evidence")
        self.assertEqual(completion["dual_strength_indexes"], [0, 1])
