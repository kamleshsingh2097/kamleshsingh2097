"""Tests for the ingredient list: eight fixed entries, and nothing else a visitor types is accepted."""

import unittest

from generators.brazier import ingredients as ing


class IngredientTests(unittest.TestCase):
    def test_there_are_eight_ingredients_in_shelf_order(self):
        self.assertEqual(len(ing.ORDER), 8)
        self.assertEqual(set(ing.ORDER), set(ing.INGREDIENTS))

    def test_names_are_parsed_leniently(self):
        for text in ("Copper Dust", "copper_dust", "  copper-dust  ", "COPPER   DUST"):
            self.assertEqual(ing.parse(text), "copper-dust")

    def test_anything_not_on_the_list_is_rejected(self):
        for text in ("", "gold", "<script>alert(1)</script>", "copper dust; rm -rf /",
                     "copper-dust\nmoonpetal", "${{ secrets.GARDEN_TOKEN }}", "x" * 500):
            self.assertIsNone(ing.parse(text), text)

    def test_every_flame_has_three_valid_colours(self):
        for item in ing.INGREDIENTS.values():
            self.assertEqual(len(item.flame), 3)
            for colour in item.flame:
                self.assertRegex(colour, r"^#[0-9A-Fa-f]{6}$")


if __name__ == "__main__":
    unittest.main()
