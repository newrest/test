"""기능 · 테스트 ID 검사의 공통 부품.

`notes/FEATURE_MAP.md`(매핑)와 테스트 파일의 바로 위 주석이 같은 ID를 말하는지 본다.
문제마다 test_N_ids.py가 이 부품을 쓴다(catalog/tests/test_2_ids.py · reservations/tests/test_3_ids.py).
ID 규칙은 CLAUDE.md 「이름 규칙」 · 「ID 규칙」을 따른다.

- 기능 ID  F-{DOMAIN}-{NNN}
- 테스트 ID T-{DOMAIN}-{NNN}-{TYPE}-{NNN} (앞 NNN = 기능 번호)
- 매핑의 「기능 매핑」 절 표: 기능 ID | 기능 | 코드 | 테스트(ID → 이름, 여럿이면 <br>) | 검증 기준 번호(문제 · 번호)
- 테스트 칸이 빈 행(아직 테스트를 만들기 전인 기능)은 건너뛴다.
"""

import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]
MAP_PATH = BASE_DIR / "notes" / "FEATURE_MAP.md"
MAP_SECTION = "## 기능 매핑"

DOMAINS = ("CATALOG", "PRICING", "PICKUP", "COMMON")
TYPES = ("FUNC", "REG", "INT", "PERF")

FEATURE_ID = re.compile(r"^F-(" + "|".join(DOMAINS) + r")-(\d{3})$")
TEST_ID = re.compile(r"^T-(" + "|".join(DOMAINS) + r")-(\d{3})-(" + "|".join(TYPES) + r")-(\d{3})$")
FIND_TEST_ID = re.compile(r"\bT-[A-Z]+-\d+-[A-Z]+-\d+")
TEST_DEF = re.compile(r"^\s*def (test_\w+)\(")
CRITERIA = re.compile(r"^(\d+) · (\S.*)$")
EMPTY_CELLS = ("", "-", "—")


@dataclass
class Row:
    line: int
    feature_id: str
    feature: str
    code: str
    tests: list = field(default_factory=list)  # [(테스트 ID, 테스트 이름)]
    criteria: str = ""
    problem: object = None  # 검증 기준 번호 칸의 문제 번호(int) — 읽지 못하면 None


@dataclass
class TestFound:
    name: str
    comment: str
    file: str
    line: int


def parse_map(text):
    """매핑 글에서 「기능 매핑」 절의 표를 읽는다. (행 목록, 읽다가 만난 오류 목록)을 돌려준다."""
    rows, errors = [], []
    in_section = False
    for number, raw in enumerate(text.splitlines(), 1):
        if raw.startswith("## "):
            in_section = raw.startswith(MAP_SECTION)
            continue
        if not in_section or not raw.lstrip().startswith("|"):
            continue
        cells = [cell.strip() for cell in raw.strip().strip("|").split("|")]
        if cells[0] == "기능 ID" or set("".join(cells)) <= set("-: "):
            continue  # 머리글 · 구분선
        if len(cells) != 5:
            errors.append(f"{number}줄: 열이 {len(cells)}개다(기능 ID | 기능 | 코드 | 테스트 | 검증 기준 번호 다섯 칸이어야 한다)")
            continue
        row = Row(line=number, feature_id=cells[0], feature=cells[1], code=cells[2], criteria=cells[4])
        found = CRITERIA.match(cells[4])
        if found:
            row.problem = int(found.group(1))
        else:
            errors.append(f"{number}줄 {cells[0]}: 검증 기준 번호 칸 「{cells[4]}」은 「문제 번호 · 번호」 꼴(예: 2 · P4)이어야 한다")
        if cells[3] not in EMPTY_CELLS:
            for entry in re.split(r"\s*<br>\s*", cells[3]):
                if not entry:
                    continue
                parts = [part.strip() for part in entry.split("→")]
                if len(parts) != 2 or not parts[0] or not parts[1]:
                    errors.append(f"{number}줄 {cells[0]}: 테스트 칸 「{entry}」는 「테스트 ID → 테스트 이름」 꼴이어야 한다")
                    continue
                row.tests.append((parts[0], parts[1]))
        rows.append(row)
    return rows, errors


def load_rows():
    rows, errors = parse_map(MAP_PATH.read_text(encoding="utf-8"))
    return rows, errors


def check_format(rows):
    """기능 ID · 테스트 ID의 꼴과, 테스트 ID의 영역 · 기능 번호가 그 행의 기능 ID와 같은지 본다."""
    errors = []
    for row in rows:
        feature = FEATURE_ID.match(row.feature_id)
        if not feature:
            errors.append(f"{row.line}줄: 기능 ID 「{row.feature_id}」가 F-{{DOMAIN}}-{{NNN}} 꼴이 아니다(DOMAIN: {' · '.join(DOMAINS)})")
        for test_id, _name in row.tests:
            test = TEST_ID.match(test_id)
            if not test:
                errors.append(
                    f"{row.line}줄: 테스트 ID 「{test_id}」가 T-{{DOMAIN}}-{{NNN}}-{{TYPE}}-{{NNN}} 꼴이 아니다(TYPE: {' · '.join(TYPES)})"
                )
            elif feature and (test.group(1), test.group(2)) != (feature.group(1), feature.group(2)):
                errors.append(f"{row.line}줄: 테스트 ID {test_id}의 영역 · 기능 번호가 기능 ID {row.feature_id}와 다르다")
    return errors


def check_duplicates(rows):
    """기능 ID · 테스트 ID가 매핑 전체에서 하나씩만 쓰였는지 본다."""
    errors = []
    features = Counter(row.feature_id for row in rows)
    tests = Counter(test_id for row in rows for test_id, _ in row.tests)
    for feature_id, count in features.items():
        if count > 1:
            errors.append(f"기능 ID {feature_id}가 매핑에 {count}번 나온다")
    for test_id, count in tests.items():
        if count > 1:
            errors.append(f"테스트 ID {test_id}가 매핑에 {count}번 나온다")
    return errors


def read_tests(path):
    """테스트 파일의 test_ 함수마다 바로 위 주석 한 줄(데코레이터는 건너뛴다)을 읽는다."""
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    found = []
    for index, line in enumerate(lines):
        match = TEST_DEF.match(line)
        if not match:
            continue
        above = index - 1
        while above >= 0 and lines[above].strip().startswith("@"):
            above -= 1
        comment = lines[above].strip() if above >= 0 and lines[above].strip().startswith("#") else ""
        found.append(TestFound(match.group(1), comment, Path(path).name, index + 1))
    return found


def test_files_for(app_dir, problem):
    """문제 N의 테스트 파일(test_N_features.py · test_N_problem.py). 아직 없으면 빈 목록이다."""
    return [path for path in (Path(app_dir) / f"test_{problem}_features.py", Path(app_dir) / f"test_{problem}_problem.py") if path.exists()]


def check_tests(rows, test_files):
    """매핑의 테스트와 테스트 파일 주석이 어긋나는 곳을 찾는다. 테스트 칸이 빈 행은 건너뛴다."""
    errors = []
    tests = [item for path in test_files for item in read_tests(path)]
    by_name = {}
    for item in tests:
        by_name.setdefault(item.name, []).append(item)

    mapped = {}  # 테스트 ID -> (행, 테스트 이름)
    for row in rows:
        for test_id, name in row.tests:
            mapped[test_id] = (row, name)
            found = by_name.get(name, [])
            if not found:
                errors.append(f"{row.line}줄 {test_id}: 테스트 {name}을(를) 테스트 파일에서 찾지 못했다")
                continue
            if len(found) > 1:
                errors.append(f"{row.line}줄 {test_id}: 테스트 이름 {name}이(가) 테스트 파일에 {len(found)}번 나온다")
                continue
            comment = found[0].comment
            if test_id not in FIND_TEST_ID.findall(comment):
                errors.append(f"{found[0].file}:{found[0].line} {name}: 바로 위 주석에 매핑의 테스트 ID {test_id}가 없다")
            elif not comment.rstrip().endswith(test_id):
                errors.append(f"{found[0].file}:{found[0].line} {name}: 테스트 ID {test_id}는 주석 끝에 있어야 한다")
            if row.feature_id not in comment:
                errors.append(f"{found[0].file}:{found[0].line} {name}: 바로 위 주석에 매핑의 기능 ID {row.feature_id}가 없다")

    used = Counter()
    for item in tests:
        ids = FIND_TEST_ID.findall(item.comment)
        if not ids:
            errors.append(f"{item.file}:{item.line} {item.name}: 바로 위 주석에 테스트 ID가 없다")
        for test_id in ids:
            used[test_id] += 1
            if test_id not in mapped:
                errors.append(f"{item.file}:{item.line} {item.name}: 주석의 테스트 ID {test_id}가 매핑에 없다")
            elif mapped[test_id][1] != item.name:
                errors.append(
                    f"{item.file}:{item.line} {item.name}: 주석의 테스트 ID {test_id}는 매핑에서 테스트 {mapped[test_id][1]}의 것이다"
                )
    for test_id, count in used.items():
        if count > 1:
            errors.append(f"테스트 ID {test_id}가 테스트 주석에 {count}번 나온다")
    return errors


class IdChecksMixin:
    """문제별 ID 검사 테스트가 같이 쓰는 검사. 쓰는 쪽이 problem(문제 번호)과 tests_dir(그 문제 테스트 폴더)를 정한다."""

    problem = None
    tests_dir = None

    def _rows(self):
        rows, errors = load_rows()
        self.assertEqual([], errors, "매핑 표를 읽지 못했다:\n" + "\n".join(errors))
        return rows

    def test_id_format(self):
        # ID 형식: 기능 ID · 테스트 ID의 꼴과 영역 · 번호 일치
        rows = [row for row in self._rows() if row.problem == self.problem]
        errors = check_format(rows)
        self.assertEqual([], errors, "ID 형식이 틀린 곳:\n" + "\n".join(errors))

    def test_ids_are_unique(self):
        # ID 중복: 매핑 전체에서 같은 ID가 둘 이상 없다
        errors = check_duplicates(self._rows())
        self.assertEqual([], errors, "중복된 ID:\n" + "\n".join(errors))

    def test_map_and_test_comments_agree(self):
        # 매핑과 테스트 주석: 같은 ID · 같은 테스트 이름을 말한다
        rows = [row for row in self._rows() if row.problem == self.problem]
        rows_with_tests = [row for row in rows if row.tests]
        errors = check_tests(rows_with_tests, test_files_for(self.tests_dir, self.problem))
        self.assertEqual([], errors, "매핑과 테스트 주석이 어긋난 곳:\n" + "\n".join(errors))
