import unittest

from training.language_quality import analyze_portuguese_sanity


class PortugueseSanityTests(unittest.TestCase):
    def test_clear_portuguese_has_no_obvious_corruption_flags(self):
        result = analyze_portuguese_sanity(
            "A HARUNEXA está aprendendo português brasileiro. "
            "O modelo precisa responder com clareza, coerência e respeito."
        )
        self.assertEqual(result["status"], "no_obvious_corruption")
        self.assertEqual(result["flags"], [])

    def test_pseudo_language_is_flagged_for_human_review(self):
        result = analyze_portuguese_sanity(
            "Zrqkstr blenx trask vlorp qzenn drakst frlomp. "
            "Qzenn vlorp blenx trask zrakt frlomp drakst. "
            "Vlorp qzenn zrakt blenx trask frlomp drakst."
        )
        self.assertEqual(result["status"], "likely_corrupt")
        self.assertIn("few_portuguese_function_words", result["flags"])
        self.assertIn("long_consonant_run", result["flags"])

    def test_modern_task_output_with_archaic_play_dialogue_is_flagged(self):
        result = analyze_portuguese_sanity(
            "«Tu, Coroni, 20.--«Ah!»\\n\\nCLEON.\\n\\n"
            "--Não é que me lembra, disse elle.\\n"
            "--Vou-me o meu amigo, disse ella.\\n"
            "--Para que eu não é?"
        )
        self.assertEqual(result["status"], "likely_corrupt")
        self.assertIn("literary_corpus_style_intrusion", result["flags"])

    def test_unicode_replacement_is_never_silently_accepted(self):
        result = analyze_portuguese_sanity("Resposta com caractere \ufffd inválido.")
        self.assertIn("unicode_replacement_character", result["flags"])
        self.assertEqual(result["status"], "human_review_required")

    def test_empty_response_is_flagged(self):
        result = analyze_portuguese_sanity("   ")
        self.assertEqual(result["status"], "likely_corrupt")
        self.assertIn("empty_response", result["flags"])

    def test_short_valid_answer_is_not_rejected_by_word_count_heuristics(self):
        result = analyze_portuguese_sanity("Sim, posso ajudar.")
        self.assertEqual(result["status"], "no_obvious_corruption")


if __name__ == "__main__":
    unittest.main()
