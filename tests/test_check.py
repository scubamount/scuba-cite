import unittest

from scuba_cite.check import Checker
from scuba_cite.read import Claim

SHIP = """The loss of the Marigold

The steamer Marigold left Port Ellery on 13 November 1874 with 212 people on board. Her captain was Josiah Penrow.

Shortly after midnight she ran onto the Hag Rocks in thick fog. She sank within 35 minutes. Sixty-one people died.

The wreck was found in 1971 by two divers, Tom Vale and Ada Merrin. It lies at a depth of 41 metres. Merrin drew the first
plan of the site. Vale raised the bell in 1988. The hull did not break.
"""
PORT = """# Port Ellery harbour in 2025

The harbour had a good year. The number of ships rose from 3,870 to 4,120. Lena Varga is the chief executive officer.

| | 2024 | 2025 |
|---|---|---|
| Cargo (million tonnes) | 9.6 | 10.4 |
| Containers | 218,000 | 241,500 |

"We need a deeper channel," says Varga. The United States is the largest market.
"""
FARM = """The solar farm of Dunmore

Building began on 3 March 2021 and ended on 28 November 2022. The farm has 84,000 panels on 52 hectares and an output of
37.5 MW. In 2023 it delivered 41.2 GWh, in 2024 43.9 GWh. The hall stays at 22 °C. Each box weighs 9 kg. The BW-40 pump moves 12 litres.

Alice Fenwick runs the farm. Her deputy is Bruno Salt. Salt joined in 2022. The brothers Otto and Karl Lemmer built the hall.

Fewer than half of the guides work in winter. Most visitors come by train. The guide sings after the tour. The north gate has 14
lamps, the south gate 9. The farm lost 5 panels in 2023 and 3 in 2024. The city paid 230 euros and the state 148.

- Monday to Friday: 9:00 to 16:30
- Saturday: 10:00 to 14:00
- Sunday: closed

| Year | Visitors | Tours |
|---|---|---|
| 2023 | 22,750 | 240 |
| 2024 | 21,900 | 305 |
"""


class Check(unittest.TestCase):
    checker = Checker({1: SHIP, 2: PORT, 4: FARM})

    def verdict(self, text, *cites):
        return self.checker.check(Claim(1, text, list(cites)))

    def assertVerdict(self, verdict, text, *cites):
        result = self.verdict(text, *cites)
        self.assertEqual(result["verdict"], verdict, result)
        return result

    def test_supported(self):
        for text in ("The Marigold sank in 35 minutes.", "On November 13, 1874 the ship left Port Ellery with 212 people.", "61 people died.",
                     "Ada Merrin drew the first plan.", "Tom Vale raised the bell in 1988.", "The hull did not break."):
            self.assertVerdict("supported", text, 1)
        for text in ("Cargo was 10.4 million tonnes in 2025.", "Containers rose from 218,000 to 241,500.", "The US is the largest market.",
                     "Varga said: \"We need a deeper channel.\"", "The CEO is Lena Varga.", "About 4,000 ships came, up from 3,870."):
            self.assertVerdict("supported", text, 2)

    def test_other_number(self):
        result = self.assertVerdict("other number", "The wreck was found in 1972 by two divers.", 1)
        self.assertEqual((result["differs"], result["source_line"]), ([["1972", "1971"]], 7))
        self.assertVerdict("other number", "The wreck lies at a depth of 41 feet.", 1)

    def test_a_number_from_the_next_sentence_is_found(self):
        self.assertVerdict("other number", "Vale raised the bell in 1971.", 1)

    def test_other_source(self):
        result = self.assertVerdict("other source", "Two divers found the wreck in 1971.", 2)
        self.assertEqual((result["source"], result["passage"][:9]), (1, "The wreck"))

    def test_not_found(self):
        for text in ("The Marigold carried gold from Peru.", "Ada Merrin raised the bell in 1988.", "Karl Merrin drew the first plan.",
                     "Her captain was Tom Vale.", "The hull broke.", "She did not sink within 35 minutes."):
            self.assertVerdict("not found", text, 1)
        self.assertVerdict("not found", "The number of ships fell from 3,870 to 4,120.", 2)
        self.assertVerdict("not found", "Varga says: \"We need a new deeper channel.\"", 2)

    def test_no_text(self):
        self.assertVerdict("no text", "Two divers found the wreck.", 3)

    def test_two_sources_may_carry_a_claim_together(self):
        text = "The wreck lies at 41 metres, and the harbour had 4,120 ships."
        result = self.assertVerdict("supported", text, 1, 2, 4)
        self.assertEqual((result["together"], result["not_found_in"]), ([1, 2], [4]))
        self.assertVerdict("not found", text, 1)

    def test_every_cited_source_is_named_that_has_no_file_or_does_not_hold_the_claim(self):
        self.assertEqual(self.assertVerdict("supported", "The wreck was found in 1971.", 1, 2)["not_found_in"], [2])
        result = self.assertVerdict("no text", "The wreck was found in 1971.", 1, 77, 88)
        self.assertEqual((result["no_text"], result["source"]), ([77, 88], 1))
        result = self.assertVerdict("no text", "The ship carried gold from Peru.", 1, 77)
        self.assertEqual((result["no_text"], result["not_found_in"]), ([77], [1]))
        self.assertEqual(self.assertVerdict("other number", "The wreck was found in 1972.", 1, 77)["no_text"], [77])

    def test_a_number_stands_beside_its_own_word_and_year(self):
        for text in ("The farm has 52 panels on 84,000 hectares.", "In 2023 it delivered 43.9 GWh, in 2024 41.2 GWh.",
                     "In 2023 the farm delivered 43.9 GWh.", "Building ended on 3 March 2021.", "Building began on 28 November 2022.",
                     "The pump moves 40 litres.", "On Saturday the farm is open from 9:00 to 16:30."):
            self.assertVerdict("other number", text, 4)
        self.assertEqual(self.verdict("The farm has 52 panels on 84,000 hectares.", 4)["differs"],
                         [["52", "84,000"], ["84,000 hectares", "52 hectares"]])
        for text in ("The farm stands on 52 hectares and has 84,000 panels.", "It delivered 43.9 GWh in 2024 and 41.2 GWh in 2023.",
                     "The BW-40 moves 12 litres.", "Building ended on 28 November 2022.", "On Saturday the farm is open from 10:00 to 14:00."):
            self.assertVerdict("supported", text, 4)

    def test_a_number_stands_in_the_right_row_and_column(self):
        for text in ("In 2024 there were 22,750 visitors.", "In 2024 there were 21,900 tours.",
                     "Visitors went from 21,900 in 2023 to 22,750 in 2024."):
            self.assertVerdict("other number", text, 4)
        for text in "In 2023 there were 22,750 visitors and 240 tours.", "Visitors went from 22,750 in 2023 to 21,900 in 2024.":
            self.assertVerdict("supported", text, 4)
        cars = "Cars\n\n| Model | Battery | Range when new | Range after 100,000 km |\n|---|---|---|---|\n" \
               "| Aria 40 | 40 kWh | 251 km | 226 km |\n| Eon 7 | 24 kWh | 142 km | 117 km |\n"
        for text, verdict in (("After 100,000 km the Aria 40 had a range of 226 km.", "supported"),
                              ("The Aria 40 had a range of 226 km when new.", "other number"),
                              ("The Eon 7 had a range of 251 km when new.", "other number"),
                              ("The Eon 7 had a range of 142 km when new.", "supported")):
            self.assertEqual(Checker({1: cars}).check(Claim(1, text, [1]))["verdict"], verdict, text)

    def test_a_number_for_which_the_source_leaves_out_the_word_is_accepted(self):
        for text in "The south gate has 9 lamps.", "The farm lost 3 panels in 2024.", "In 2024 the farm lost 3 panels.":
            self.assertVerdict("supported", text, 4)

    def test_facts_can_come_in_another_order(self):
        self.assertVerdict("supported", "The state paid 148 euros and the city 230.", 4)
        self.assertVerdict("other number", "The city paid 148 euros and the state 230.", 4)
        self.assertVerdict("supported", "The north gate has 14 lamps, and 9 lamps stand at the south gate.", 4)

    def test_a_name_belongs_to_one_person(self):
        self.assertEqual(self.assertVerdict("not found", "Alice Salt runs the farm.", 4)["differs"], [["Alice Salt", "Bruno Salt"]])
        self.assertVerdict("not found", "Tom Merrin and Ada Vale found the wreck in 1971.", 1)
        self.assertVerdict("not found", "Vale drew the first plan of the site, and Merrin raised the bell in 1988.", 1)
        for text in "Bruno Salt joined in 2022.", "Otto Lemmer built the hall with Karl Lemmer.", "Fenwick runs the farm.":
            self.assertVerdict("supported", text, 4)

    def test_another_unit_is_another_number(self):
        for text in ("Each box weighs 9 lb.", "The hall stays at 22 °F.", "The hall stays at 22 degrees Fahrenheit.",
                     "The farm has an output of 37.5 kW.", "In 2023 it delivered 41.2 MWh.", "The farm has 84,000 panels on 52 km²."):
            self.assertVerdict("other number", text, 4)
        self.assertEqual(self.verdict("The farm has an output of 37.5 kW.", 4)["differs"], [["37.5 kilowatts", "37.5 megawatts"]])
        for text in "Each box weighs 9 kilograms.", "The hall stays at 22 degrees.", "The farm has an output of 37.5 megawatts.":
            self.assertVerdict("supported", text, 4)

    def test_words_of_comparison_are_compared(self):
        for text, differs in (("More than half of the guides work in winter.", ["More", "Fewer"]),
                              ("All visitors come by train.", ["All", "Most"]), ("The guide sings before the tour.", ["before", "after"])):
            self.assertEqual(self.assertVerdict("not found", text, 4)["differs"], [differs], text)
        self.assertVerdict("not found", "On Sunday the farm is open.", 4)
        for words in "more than", "fewer than", "over", "under":
            result = self.assertVerdict("other number", f"The farm has {words} 84,000 panels.", 4)
            self.assertEqual((result["differs"], result["missing"]), ([[f"{words} 84,000", "84,000"]], [f"{words} 84,000"]))
        for words in "about", "at least", "up to":
            self.assertVerdict("supported", f"The farm has {words} 84,000 panels.", 4)
        self.assertEqual(self.assertVerdict("supported", "The farm has more than 80,000 panels.", 4)["missing"], [])

    def test_a_not_on_one_side_only(self):
        checker = Checker({1: "Night work\n\nAbout 43% of the night group fell asleep at the wheel, against 18% of the day group. "
                              "The study does not show that night shifts cause accidents. A walk helped the nurses, coffee did not.\n\n"
                              "The bus no longer runs at night. The clinic lost two nurses in May; the other clinics never did.\n"})
        for text, verdict in (("The study shows that night shifts cause accidents.", "not found"),
                              ("The study does not show that night shifts cause accidents.", "supported"),
                              ("Coffee helped the nurses.", "not found"), ("A walk helped the nurses.", "supported"),
                              ("The bus runs at night.", "not found"), ("The bus no longer runs at night.", "supported"),
                              ("The clinic never lost two nurses in May.", "not found"), ("The clinic lost two nurses in May.", "supported")):
            self.assertEqual(checker.check(Claim(1, text, [1]))["verdict"], verdict, text)

    def test_a_sentence_with_two_sides(self):
        checker = Checker({1: "The vote\n\nIn the vitamin group 38% fell at least once, in the placebo group 37%. The council passed the plan by 7 votes to 4. "
                              "The Coast Party voted for it, the Labour Union voted against it. Homes that had used oil saved 460 euros, homes that "
                              "had used gas saved 190. In 1977 Otto Lemmer sold his half, and Karl Lemmer stayed. Half of them came by train."})
        for text, verdict in (("In the placebo group 38% fell at least once.", "not found"), ("In the vitamin group 38% fell at least once.", "supported"),
                              ("In the placebo group 37% fell at least once.", "supported"), ("The council passed the plan by 4 votes to 7.", "other number"),
                              ("The council rejected the plan by 7 votes to 4.", "not found"), ("The Labour Union voted for it.", "not found"),
                              ("The Labour Union voted against it.", "supported"), ("Homes that had used gas saved 460 euros.", "not found"),
                              ("Homes that had used gas saved 190 euros.", "supported"), ("Karl Lemmer sold his half in 1977.", "not found"),
                              ("Otto Lemmer sold his half in 1977.", "supported"), ("Most of them came by train.", "not found")):
            self.assertEqual(checker.check(Claim(1, text, [1]))["verdict"], verdict, text)

    def test_a_number_inside_a_name(self):
        checker = Checker({1: "Start\n\n| Platform | Startup |\n|---|---|\n| Linux x86-64 | 45 ms |\n| Windows x86-64 | 71 ms |\n"})
        for text, verdict in ("On Linux x86-64 the startup takes 45 ms.", "supported"), ("On Linux x86-64 the startup takes 71 ms.", "other number"):
            self.assertEqual(checker.check(Claim(1, text, [1]))["verdict"], verdict, text)

    def test_a_range_is_compared_with_a_range(self):
        checker = Checker({1: "The fair\n\nMore than 300 people came. People over 65 paid nothing. It lasted for two days. "
                              "The rain fell on 9 hours or more."})
        for text, verdict in (("Fewer than 300 people came.", "other number"), ("Over 300 people came.", "supported"),
                              ("People under 65 paid nothing.", "other number"), ("It lasted over two days.", "supported"),
                              ("The rain fell on more than 9 hours.", "supported")):
            self.assertEqual(checker.check(Claim(1, text, [1]))["verdict"], verdict, text)

    def test_small_words_that_the_passage_lacks_are_shown(self):
        for text, missing in (("Only the farm has 84,000 panels.", ["Only"]), ("The farm has at least 84,000 panels.", ["at least"]),
                              ("Bruno Salt joined before 2022.", ["before"]), ("Half the farm has 84,000 panels.", ["Half"])):
            self.assertEqual(self.assertVerdict("supported", text, 4)["missing"], missing)

    def test_a_quote_stands_word_for_word_in_any_quotation_marks(self):
        for marks in '""', "“”", "‘’", "''", "«»", "„“":
            self.assertVerdict("supported", f"Varga said: {marks[0]}We need a deeper channel.{marks[1]}", 2)
            self.assertVerdict("not found", f"Varga said: {marks[0]}We need a new deeper channel.{marks[1]}", 2)
        self.assertVerdict("supported", "The harbours' ships and the ships' harbour had a good year.", 2)

    def test_numbers_with_a_decimal_comma(self):
        checker = Checker({1: "La ferme\n\nLa perte dans les cables est de 3,5 pour cent. La ferme coûte 1.234,56 euros."})
        for text, verdict in (("La perte dans les cables est de 3,5 pour cent.", "supported"),
                              ("La perte dans les cables est de 5,3 pour cent.", "other number"),
                              ("La perte dans les cables est de 5 pour cent.", "other number"), ("La ferme coûte 1234.56 euros.", "supported")):
            self.assertEqual(checker.check(Claim(1, text, [1]))["verdict"], verdict, text)

    def test_a_claim_that_joins_distant_facts_fails_and_says_where_they_stand(self):
        result = self.assertVerdict("not found", "Of the 212 people on board, 61 died.", 1)
        self.assertEqual(result["elsewhere"], [["61", 5]])
        self.assertEqual(self.verdict("Building ended on 3 March 2021.", 4)["elsewhere"], [])          # 3 stands in the passage, at the wrong place
        self.assertVerdict("supported", "Of the 212 people on board", 1)

    def test_changed_facts_still_fail_in_other_words(self):
        for source, fair, wrong in (
            ("The north gate admitted 42 visitors on 7 June 2025.", "On 7 June 2025, 42 people entered through the north gate.",
             "On 7 July 2025, 42 people entered through the north gate."),
            ("The crossing at High Bank opened in 1968.", "Since 1968, people have crossed at High Bank.",
             "Since 1968, people have crossed at Red Bank."),
            ("The pilot ran for 15 hours.", "The pilot took 15 hours to complete.", "The pilot took 15 minutes to complete."),
            ("Five vans each hold eight workers.", "The crew has 5 vans with room for eight each.", "The crew has 8 vans with room for eight each."),
            ("Aster received the contract in 2019.", "Aster received the contract in 2019.", "Birch received the contract in 2019."),
            ("The east pool had more swimmers than the west pool.", "The west pool had fewer swimmers than the east pool.",
             "The west pool had more swimmers than the east pool."),
            ("The mill did not reopen in 2008.", "Production at the mill did not resume in 2008.", "Production at the mill resumed in 2008."),
            ("The mill reopened in 2008.", "Production at the mill resumed in 2008.", "Production at the mill did not resume in 2008."),
            ("Demand increased after the launch.", "There was more demand following the launch.", "There was less demand following the launch."),
            ("Rain was associated with delays.", "Delays coincided with rain.", "Delays were caused by rain."),
            ("Flooding caused outages.", "Outages were caused by flooding.", "Outages caused flooding."),
            ("Le trajet dure 15 heures.", "Il faut 15 h pour le trajet.", "Il faut 15 min pour le trajet."),
            ("Le chantier a démarré le 4 février 2025.", "Les travaux ont débuté le 4 février 2025.", "Les travaux ont débuté le 4 avril 2025."),
            ("Les ventes ont augmenté en 2022.", "En 2022, les ventes sont en hausse.", "En 2022, les ventes sont en baisse."),
            ("La route n’a pas rouvert en 2010.", "La circulation n’a pas repris en 2010.", "La circulation a repris en 2010."),
            ("Les orages coïncident avec les pannes.", "Les pannes sont liées aux orages.", "Les pannes sont dues aux orages."),
        ):
            checker = Checker({1: source})
            with self.subTest(source=source):
                good = checker.check(Claim(1, fair, [1]))
                bad = checker.check(Claim(1, wrong, [1]))
                self.assertIn(good["verdict"], ("supported", "review words"), good)
                self.assertIn(bad["verdict"], ("other number", "not found"), bad)

    def test_every_claim_gets_an_answer(self):
        for text in "", "...", "1", "The", "[]", "\u202e\x1b[31m", "“”", "- - -", "a" * 5000, "1 to 2 to " * 2000, "more than", "at most 5":
            self.assertIn("verdict", self.verdict(text, 1), text)
        self.assertEqual(Checker({1: ""}).check(Claim(1, "A ship sank.", [1]))["verdict"], "not found")
        for a, b in ("A ship sank.", ""), ("A ship", "A storm"):            # a source without a sentence
            result = Checker({1: a, 2: b}).check(Claim(1, "A ship sank in the storm.", [1, 2]))
            self.assertEqual(result["verdict"], "review words")
            self.assertNotIn("together", result)


if __name__ == "__main__":
    unittest.main()
