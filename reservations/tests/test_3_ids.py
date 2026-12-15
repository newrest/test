"""문제 3의 기능 · 테스트 ID 검사.

문제 3의 ID(매핑 `notes/FEATURE_MAP.md`의 「검증 기준 번호」 칸이 `3 · …`인 행)가 형식 · 중복 · 테스트 주석과 맞는지 본다.
테스트 칸이 빈 행(아직 테스트를 만들기 전인 기능)은 건너뛴다. 공통 로직은 catalog/tests/ids.py, 규칙은 CLAUDE.md 「ID 규칙」이다.
"""

from pathlib import Path

from django.test import SimpleTestCase

from catalog.tests.ids import IdChecksMixin

TESTS_DIR = Path(__file__).resolve().parent


class Problem3IdTests(IdChecksMixin, SimpleTestCase):
    problem = 3
    tests_dir = TESTS_DIR
