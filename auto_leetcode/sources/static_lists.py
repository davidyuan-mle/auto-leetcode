"""Static curated problem lists (Grind 169)."""

from __future__ import annotations

from auto_leetcode.db import Database
from auto_leetcode.sources.base import DataSource

# Grind 169 problem IDs (well-known interview prep list)
GRIND_169 = {
    1, 3, 4, 5, 7, 8, 11, 13, 14, 15, 17, 19, 20, 21, 22, 23, 24, 25, 26,
    33, 34, 36, 39, 42, 46, 48, 49, 50, 53, 54, 55, 56, 57, 62, 67, 69, 70,
    72, 73, 74, 75, 76, 78, 79, 84, 91, 98, 100, 101, 102, 104, 105, 108,
    110, 121, 124, 125, 127, 128, 130, 131, 133, 134, 136, 138, 139, 141,
    143, 146, 150, 152, 153, 155, 169, 189, 190, 191, 198, 199, 200, 206,
    207, 208, 210, 211, 212, 215, 217, 226, 227, 230, 232, 235, 236, 238,
    242, 252, 253, 261, 268, 269, 271, 278, 281, 283, 295, 297, 300, 310,
    322, 328, 332, 338, 339, 347, 355, 371, 377, 378, 380, 383, 394, 395,
    409, 416, 417, 424, 435, 438, 443, 448, 449, 450, 572, 621, 647, 658,
    662, 692, 695, 704, 721, 733, 739, 743, 763, 844, 853, 875, 876, 895,
    973, 981, 994, 1046, 1143, 1235, 1249, 1293, 1443, 1448, 1480, 1539,
}


class StaticListsSource(DataSource):
    name = "static_lists"

    def fetch(self, db: Database, config: dict) -> int:
        # Static lists don't fetch — they just provide the ID set for scoring
        return len(GRIND_169)

    @staticmethod
    def is_grind_169(problem_id: int) -> bool:
        return problem_id in GRIND_169
