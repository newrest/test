"""문제 2의 기능 · 테스트 ID 검사 + ID 검사 부품(ids.py) 자체 점검.

문제 2의 ID(매핑 `notes/FEATURE_MAP.md`의 「검증 기준 번호」 칸이 `2 · …`인 행)가 형식 · 중복 · 테스트 주석과 맞는지 본다.
테스트 칸이 빈 행(아직 테스트를 만들기 전인 기능)은 건너뛴다. 규칙은 CLAUDE.md 「ID 규칙」이다.
"""

import tempfile
from pathlib import Path

from django.test import SimpleTestCase

from catalog.tests import ids

TESTS_DIR = Path(__file__).resolve().parent

HEADER = "## 기능 매핑\n\n| 기능 ID | 기능 | 코드 | 테스트 | 검증 기준 번호 |\n|---|---|---|---|---|\n"


class Problem2IdTests(ids.IdChecksMixin, SimpleTestCase):
    problem = 2
    tests_dir = TESTS_DIR


class IdCheckerSelfTests(SimpleTestCase):
    """검사 부품이 잘못된 ID를 실제로 잡는지 가짜 매핑 · 가짜 테스트 파일로 확인한다."""

    def _rows(self, body):
        rows, errors = ids.parse_map(HEADER + body)
        self.assertEqual([], errors)
        return rows

    def _check_tests(self, row_text, test_source):
        rows = self._rows(row_text)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "test_9_features.py"
            path.write_text(test_source, encoding="utf-8")
            return ids.check_tests(rows, [path])

    def test_good_ids_have_no_errors(self):
        rows = self._rows("| F-PRICING-004 | 배너 | a.py:f | T-PRICING-004-FUNC-001 → test_p4_banner | 2 · P4 |\n")
        self.assertEqual([], ids.check_format(rows))
        self.assertEqual([], ids.check_duplicates(rows))

    def test_bad_format_is_caught(self):
        rows = self._rows(
            "| F-PRICE-4 | 배너 | a.py:f | T-PRICING-004-FUNC-001 → test_a | 2 · P4 |\n"
            "| F-PRICING-005 | 합계 | a.py:f | T-PRICING-006-FUNC-001 → test_b<br>T-PRICING-005-XXX-001 → test_c | 2 · P5 |\n"
        )
        errors = "\n".join(ids.check_format(rows))
        self.assertIn("기능 ID 「F-PRICE-4」", errors)
        self.assertIn("T-PRICING-006-FUNC-001의 영역 · 기능 번호가 기능 ID F-PRICING-005와 다르다", errors)
        self.assertIn("테스트 ID 「T-PRICING-005-XXX-001」", errors)

    def test_duplicate_ids_are_caught(self):
        rows = self._rows(
            "| F-PRICING-004 | 배너 | a.py:f | T-PRICING-004-FUNC-001 → test_a | 2 · P4 |\n"
            "| F-PRICING-004 | 배너 | a.py:f | T-PRICING-004-FUNC-001 → test_b | 2 · P4 |\n"
        )
        errors = "\n".join(ids.check_duplicates(rows))
        self.assertIn("기능 ID F-PRICING-004가 매핑에 2번", errors)
        self.assertIn("테스트 ID T-PRICING-004-FUNC-001가 매핑에 2번", errors)

    def test_row_without_tests_is_skipped(self):
        rows = self._rows("| F-PRICING-004 | 배너 | a.py:f |  | 2 · P4 |\n| F-PRICING-005 | 합계 | a.py:f | - | 2 · P5 |\n")
        self.assertEqual([], ids.check_format(rows))
        self.assertEqual([], [row for row in rows if row.tests])

    def test_matching_comment_has_no_errors(self):
        errors = self._check_tests(
            "| F-PRICING-004 | 배너 | a.py:f | T-PRICING-004-FUNC-001 → test_p4_banner | 2 · P4 |\n",
            "class A:\n    # 기능: 배너 (P4) · F-PRICING-004 · T-PRICING-004-FUNC-001\n    def test_p4_banner(self):\n        pass\n",
        )
        self.assertEqual([], errors)

    def test_comment_mismatches_are_caught(self):
        errors = "\n".join(
            self._check_tests(
                "| F-PRICING-004 | 배너 | a.py:f | T-PRICING-004-FUNC-001 → test_p4_banner<br>T-PRICING-004-FUNC-002 → test_p4_missing | 2 · P4 |\n",
                "class A:\n"
                "    # 기능: 배너 · F-PRICING-004 · T-PRICING-004-FUNC-009\n"
                "    def test_p4_banner(self):\n        pass\n\n"
                "    def test_p4_no_comment(self):\n        pass\n",
            )
        )
        self.assertIn("test_p4_banner: 바로 위 주석에 매핑의 테스트 ID T-PRICING-004-FUNC-001가 없다", errors)
        self.assertIn("test_p4_missing을(를) 테스트 파일에서 찾지 못했다", errors)
        self.assertIn("test_p4_no_comment: 바로 위 주석에 테스트 ID가 없다", errors)
        self.assertIn("주석의 테스트 ID T-PRICING-004-FUNC-009가 매핑에 없다", errors)
