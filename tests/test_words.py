import unittest

from scuba_cite.words import UNITS, holds, stem, tokens


def numbers(text):
    return [t.key for t in tokens(text) if t.kind == "number"]


class Words(unittest.TestCase):
    def test_a_number_can_be_written_in_many_ways(self):
        for text in "1,200,000 people", "1.2 million people", "1\u00a0200\u00a0000 people", "1.2M people":
            self.assertEqual(numbers(text), ["1200000"], text)
        self.assertEqual(numbers("Sixty-one of twenty divers, a dozen ships, three hundred men"), ["61", "20", "12", "300"])
        self.assertEqual(numbers("from 71.2 to 78.9 million"), ["71200000", "78900000"])
        self.assertEqual(numbers("from 2024 to 1.9 million"), ["2024", "1900000"])
        self.assertEqual(numbers("1914-1918, 007, -2.5, 02:20 and 5.0"), ["1914", "1918", "7", "-2.5", "2:20", "5"])

    def test_a_decimal_comma_is_a_decimal_point(self):
        self.assertEqual(numbers("3,5 and 12,75 and 0,125 and 1.234,56"), ["3.5", "12.75", "0.125", "1234.56"])
        self.assertEqual(numbers("3,500 and 1,234,567 and 1,2,3"), ["3500", "1234567", "1", "2", "3"])

    def test_versions_and_decades_are_not_plain_numbers(self):
        self.assertEqual(numbers("Python 3.10, v3.1 and 3.46.0 in the 1990s, 10s"), ["3.10", "3.1", "3.46.0", "1990s", "10"])

    def test_dates_have_one_form(self):
        for text in "on 2025-09-16", "on 16 September 2025", "on Sept. 16th, 2025", "on September 16, 2025":
            self.assertEqual(numbers(text), ["16", "september", "2025"], text)
        self.assertEqual(numbers("It may rain. They march in March"), ["march"])

    def test_units_and_money_have_one_form(self):
        def keys(text):
            return {t.key for t in tokens(text) if t.kind != "stop"}
        for a, b in (("5 km/h", "5 kilometres per hour"), ("40%", "40 per cent"), ("€35 million", "35 million euros"),
                     ("180 ms", "180 milliseconds"), ("5 tonnes of CO2", "5 tonnes of carbon dioxide"), ("30 °C", "30 degrees"),
                     ("25 µg", "25 micrograms"), ("12 kV", "12 kilovolts"), ("a 9-lb box", "a 9 pounds box"), ("52 km²", "52 square kilometres"),
                     ("5 mg/l", "5 milligrams per litre"), ("41 GWh", "41 gigawatt-hours"), ("72°F", "72 degrees Fahrenheit"), ("9 a.m.", "9 am")):
            self.assertEqual(keys(a), keys(b), a)
        for text in "12 F-35 jets", "In 1904 A. Rey", "the 1990s":
            self.assertFalse(keys(text) & UNITS, text)

    def test_forms_of_a_word_meet(self):
        for forms in ("ships ship", "measured measure measurement", "harbour harbors", "cities city", "metre meters", "sank sunk",
                      "travelled traveling", "covered cover", "organised organize", "oldest old", "fell drop declined"):
            self.assertEqual(len({stem(w) for w in forms.split()}), 1, forms)

    def test_only_a_number_that_is_marked_as_rounded_may_be_rounded(self):
        def ok(claim, source):
            return holds(numbers(source), next(t for t in tokens(claim) if t.kind == "number"))
        self.assertTrue(ok("about 11,000 metres", "10,916 metres"))
        self.assertTrue(ok("more than 4,000 ships", "4,700 ships"))
        self.assertTrue(ok("less than 5,000 ships", "4,200 ships"))
        self.assertTrue(ok("1.3 million pumps", "1,284,500 pumps"))
        self.assertTrue(ok("in the 1990s", "in 1994"))
        self.assertFalse(ok("11,000 metres", "10,916 metres"))
        self.assertFalse(ok("about 4,000 ships", "4,700 ships"))
        self.assertFalse(ok("30 million", "27.9 million"))


if __name__ == "__main__":
    unittest.main()
