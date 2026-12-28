# Result on bench/test

Written by `python3 bench/run.py --write`.

| Right claims | Claims | Called wrong |
|---|---:|---:|
| Close to the words of the source | 72 | 7 |
| In other words | 24 | 23 |

| Wrong claims | Copies | Found | Verdicts |
|---|---:|---:|---|
| A digit or number word changed | 136 | 135 | 102 other number, 33 not found |
| A number from elsewhere in the source | 123 | 118 | 96 other number, 22 not found |
| Two numbers of the claim exchanged | 46 | 35 | 28 other number, 7 not found |
| Another unit, "miles" for "kilometres" | 40 | 40 | 34 other number, 6 not found |
| Another name from the source | 44 | 43 | 43 not found |
| The first name of one, the last name of another | 37 | 37 | 37 not found |
| Another source cited | 792 | 792 | 715 other source, 76 not found, 1 other number |
| A claim that no source holds | 24 | 23 | 23 not found |
| A wrong claim in the words of its source | 36 | 19 | 15 not found, 4 other number |
| A "not" added | 26 | 23 | 23 not found |
| "More than" or "fewer than" put before a number | 31 | 30 | 28 other number, 2 not found |
| A comparison turned around, "after" for "before" | 15 | 10 | 9 not found, 1 other number |
| A word turned around, "rose" for "fell" | 21 | 14 | 14 not found |

## Right claims called wrong

- The steamer Marigold sank in November 1874 after it ran onto the Hag Rocks in thick fog. [3] *not found*
- Of the 212 people on board, 61 died. [3] *not found*
- Port Ellery handled 10.4 million tonnes of cargo in 2025, 8 percent more than in 2024. [5] *not found*
- Cruise passengers fell to 88,000 because two companies moved their ships to other ports. [5] *not found*
- Northlight Energy spent 84 million euros on building the station. [6] *not found*
- Finlog needs Python 3.11 or newer, and version 4.3 will drop support for Windows 10. [8] *not found*
- The Halcyon has served the line since April 2022. [9] *not found*
- Poachers are the likely reason why there are fewer groupers. [1] *not found*
- The authors want to stop boats from dropping anchor there. [1] *not found*
- The reef will take roughly a decade and a half to heal. [2] *not found*
- Dead coral is overgrown with food for parrotfish, which would explain why there are more of them. [2] *not found*
- The warning cannon at the cape never fired that night, because there was no powder left. [3] *not found*
- It took little more than half an hour for the ship to go down. [3] *not found*
- Quill got the job after she was widowed. [4] *not found*
- In a strong gale nobody may go up. [4] *not found*
- Fishermen worry about what the digging will do to the mussels. [5] *not found*
- The port has not done this well for seventeen years. [5] *not found*
- Sand in the water wore the blades down faster than expected, according to the chief engineer. [6] *not found*
- A lack of capacity in the power line holds up an expansion. [6] *not found*
- Crabs seem to recognise damaged homes by their scent. [7] *not found*
- A trial outdoors with more than a hundred animals should follow. [7] *not found*
- Loading a big file is about three times as fast. [8] *not found*
- People who live on the island pay less than a third of the normal fare. [9] *not found*
- Problems with the battery held up the handover of the ship. [9] *not found*
- Trains along the coast stood still for more than two months. [10] *not found*
- The head of the town had ignored the bad state of the defences. [10] *not found*
- A man who once sued against the project now makes money with it. [11] *not found*
- Silt brought in by the sea has lifted the land by almost a quarter of a metre. [11] *not found*
- The rise has become more than twice as fast in recent decades. [12] *not found*
- Part of the change comes from the ground, which is slowly going down. [12] *not found*

## Wrong claims called supported

- digit: Kestrel Bank was surveyed by four divers between 4 and 19 May 2023. [1]
- number: Live coral on the north reef fell from 38 percent in 2019 to 27 percent in 2023. [1]
- number: In March 2021 the water was warmer than 30 degrees for 52 days, and a third of the shallow corals bleached. [1]
- number: The number of containers rose from 218,000 to 3,870. [5]
- number: The station at Skerry Sound has 18 turbines of 1.5 megawatts each. [6]
- number: Importing 10,000 dives now takes 3.1 seconds instead of 4.1.3 seconds. [8]
- swap: Tom Vale and Ada Merrin found the wreck on 41 August 1971 at a depth of 2 metres. [3]
- swap: The lighthouse at Cape Dorran was built from 1824 to 1821 after plans by Edwin Strand. [4]
- swap: The number of containers rose from 241,500 to 218,000. [5]
- swap: Revenue grew from 78.9 to 71.2 million euros. [5]
- swap: Finlog 16 was released on September 4.2.0, 2025. [8]
- swap: Importing 10,000 dives now takes 9.8 seconds instead of 3.1 seconds. [8]
- swap: Peak memory use went down from 160 MB to 410 MB. [8]
- swap: The crossing takes 110 minutes, while the old ferry Petrel needed 75 minutes. [9]
- swap: On 3.9 February 1938 the water rose 9 metres above normal high tide, and the sea wall broke in four places. [10]
- swap: Until 1990 the sea rose by 3.4 mm a year on average, and since then by 1.3 mm a year. [12]
- swap: The highest water was measured on 4.1 January 1976, at 3 metres above normal high tide. [12]
- name: Dives that started before midnight and ended after it were counted twice, a bug found by Piotr Savas. [8]
- not: In March 2021 the water was not warmer than 30 degrees for 26 days, and a third of the shallow corals bleached. [1]
- not: Young corals have not returned on 11 of 18 transects. [2]
- not: Cameras recorded 1,240 fish passing through the rotors, and no dead animals were not found. [6]
- added: On 9 February 1938 the water rose 3.9 metres above normal high tide, and the sea wall broke in fewer than four places. [10]
- compare: The lighthouse at Cape Dorran was built from 1821 to 1824 before plans by Edwin Strand. [4]
- compare: The last keepers left in September 1987, and a computer in the harbour office has run the light until then. [4]
- compare: In 2024 the line carried 512,000 passengers, fewer than ever before. [9]
- compare: In 2024 the line carried 512,000 passengers, more than ever after. [9]
- compare: Until 1990 the sea rose by 1.3 mm a year on average, and until then by 3.4 mm a year. [12]
- turn: Live coral on the north reef rose from 31 percent in 2019 to 27 percent in 2023. [1]
- turn: Live coral on the south reef fell from 31 percent in 2019 to 27 percent in 2023. [1]
- turn: Coral cover on the north reef stayed at 38 percent. [1]
- turn: The number of containers fell from 218,000 to 241,500. [5]
- turn: Revenue shrank from 71.2 to 78.9 million euros. [5]
- turn: Breeding pairs of redshanks decreased from 18 in 2009 to 97 in 2020. [11]
- turn: The lowest water was measured on 3 January 1976, at 4.1 metres above normal high tide. [12]
- made-up: Piotr Savas leaves the project after this release. [8]
- twisted: Most of the shallow corals bleached in March 2021. [1]
- twisted: The trust has closed the western side to boats until the end of 2026. [2]
- twisted: The inquiry found that Captain Penrow was to blame. [3]
- twisted: The tower cost nearly half of the first estimate. [4]
- twisted: The harbour paid 60 percent of the electricity system. [5]
- twisted: Nils Okafor expects that the mud will help the mussel beds. [5]
- twisted: The study showed that the turbines do not harm whales. [6]
- twisted: The first turbine was switched on in May 2016. [6]
- twisted: Version 4.1.3 imports 10,000 dives in 3.1 seconds. [8]
- twisted: The default page size was 50 dives and is now 20. [8]
- twisted: The Petrel needs 75 minutes for the crossing. [9]
- twisted: Islanders travel for free. [9]
- twisted: In winter there are eight trips a day. [9]
- twisted: The mayor, Carl Bexley, had asked to repair the wall two years before. [10]
- twisted: Eleven people lost their lives in the storm. [10]
- twisted: The owners of the land paid 3 million euros for the project. [11]
- twisted: The data are open only to researchers from 19 countries. [12]
