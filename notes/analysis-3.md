# 문제 3 원인 분석 — 받으면 안 되는 픽업 예약이 들어온다

코드는 고치지 않았다. 문제 3 담당 서브에이전트(`analyze-cause`)의 분석 메모를 메인 대화가 옮겨 적었다. 코드 줄은 메인이 다시 열어 확인했다(`reservations/views.py:51-52,65-68`). 근거: 사람이 본 것(`notes/problems.md` 「요청 3」) · `harness/CONTRACT-3.md` 「재현」 표 · `harness/results/3/measure-repro.json` · `docs/request-3.md` · `docs/rules-3.md` · 직접 연 코드.

## 1. 요청 주소에서 코드를 따라간 길

| 단계 | 파일:줄 | 하는 일 |
|---|---|---|
| 주소 | bakery/urls.py:5 → reservations/urls.py:8 | `/reservations/new/` → `views.reservation_new` |
| 뷰 | reservations/views.py:18-27 | GET: 폼과 「예약 현황」 표(`daily_status()`)를 그린다 |
| 입력 해석 | views.py:30-39 | 매장 · 상품 · 수량 · 날짜 · 시각을 읽는다 |
| 규칙 판단 | views.py:47-70 | 수량(RP5) → 날짜 범위(RP4) → 휴무(RP1) → 영업시간(RP2) → 2시간(RP3) → 한도(RP6) 순서 |
| 저장 · 알림 | views.py:78-84 | 예약 1건 + 알림 1건을 저장하고 완료 화면을 그린다 |
| 모델 | reservations/models.py:8-18 | `PickupSetting.closed_weekday`: 0=월요일 … 6=일요일 |
| 표시 | reservations/status.py:15-40 · templates/reservations/_status.html | 저장된 예약을 서울 날짜 · 매장 · 상품별로 더해 보여 준다 (판단에는 안 쓴다) |

## 2. 원인 후보와 세 결과 하나씩 따라가기

### (가) 휴무 요일 판단 — views.py:51
`int(pickup_date.strftime("%w")) == setting.closed_weekday`
- `%w`는 0=일요일, 1=월요일 … 6=토요일이다.
- `closed_weekday`는 0=월요일 … 6=일요일이다(models.py:14, 라벨 models.py:18, `WEEKDAYS` 문자열 "월화수목금토일").
- 두 번호가 한 칸 어긋난다.
- 월요일 12-07: %w=1, 본점 휴무값 0 → 같지 않다 → 51행의 분기를 건너뛴다 → 영업시간 · 2시간 · 한도를 통과해 **접수**된다. 측정값은 「예약 완료: 확인 번호 P00001」로 일치한다.
- 일요일 12-06: %w=0, 휴무값 0 → 같다 → 52행에서 `WEEKDAYS[0]` = 「월」이라 「선택한 날(월요일)은 본점 휴무일입니다.」로 **거절**된다. 측정값과 일치한다.
- 참고로 status.py:30은 `pickup_date.weekday()`(0=월)를 쓴다. 이 앱의 요일 약속은 0=월이다.

### (나) 하루 한도 합계 — views.py:65-68
`Reservation.objects.filter(store=store, product=product, pickup_at=pickup_at)`
- `pickup_at`은 날짜 + 시각이다(views.py:42). 이 비교는 시각까지 정확히 같은 예약만 더한다.
- 11:00에 10개가 있고 12:00에 3개: 이미 있는 합계 = 0 → 0+3 ≤ 12 → 한도 안내가 안 나오고 **접수**된다. 측정값 「예약 완료: P00002」와 일치한다.
- 시각을 바꿔 가며 10개씩 접수하면(RP5 상한 10) 합계가 늘 0이라 한도 12를 넘어 20개까지 쌓인다. 점장이 본 「같은 날 20개」와 일치한다.
- 한도를 딱 채우는 경우(10+2)와 다른 날 경우: 합계가 0이어도 규칙과 같은 결과가 나온다. 측정 「같다」 두 건과 일치한다.

세 결과 모두 위 코드로 나온다. 계산값과 잰 값이 맞아서 원인으로 확정한다. 직접 돌려 확인한 것은 아니고, 코드 읽기와 `measure-repro.json`의 대조다.

## 3. 두 증상은 한 원인인가
- 서로 다른 결함 둘이다. 요일 번호 약속의 어긋남(51행)과 합계 조건의 시각 비교(65-68행)는 다른 줄 · 다른 논리다. 한쪽을 고쳐도 다른 쪽은 그대로다.
- 고치는 파일은 `reservations/views.py` 하나로 겹친다. 한 파일 · 한 함수 안에서 같이 고친다.

## 4. 고칠 방법 두 가지

| | 방법 A (추천) | 방법 B |
|---|---|---|
| 내용 | views.py에서 휴무 비교를 `pickup_date.weekday()`로 바꾸고, 합계는 픽업 날짜(서울) 하루 범위로 거른다 | 요일 약속 쪽을 %w에 맞춰 바꾸거나(설정값 · 라벨 · seed), 규칙 판단을 새 모듈로 빼서 고친다 |
| 바꾸는 파일 | 1개 (reservations/views.py) | 3개 이상 (models.py 라벨 · seeding.py · 새 모듈 + views.py) |
| 화면 값의 위험 | 문구 · 순서 · 저장은 그대로. 일요일 · 월요일 · 한도 계산만 규칙대로 바뀐다 | 설정값을 바꾸면 매장 안내 라벨(「월요일 휴무」)이 바뀐다 |
| 제약 사항 | 제약 1 · 2 · 3 모두 지킨다 | seed는 고치지 않는 파일이다. 라벨이 바뀌면 안내를 바꾸는 것이라 제약 3에 걸린다 |
| 판정 | 추천 | 후보에서 뺀다 |

## 5. 범위

- 수정 파일: reservations/views.py
- 건드리지 않을 파일(이유)
  - reservations/status.py: 이미 서울 날짜별 합계 · `weekday()`로 맞다.
  - reservations/models.py: 요일 약속의 정의다. 고치면 라벨이 바뀐다.
  - reservations/seeding.py: 고치지 않는 파일이다.
  - bakery/settings.py: 규칙 숫자(제약 3).
  - templates/reservations/ 아래 템플릿: 문구와 표 모양.
  - reservations/migrations/ · catalog/ 아래 문제 1 · 2 파일 · 테스트 · harness/
- 함께 영향받는 화면: 예약 완료 화면과 두 화면 아래 「예약 현황」 표. 코드는 안 바꾸지만 접수 결과가 저장되어 합계 · 한도 초과 표시가 달라진다(views.py:74,84 → status.py:15-40). `reservation_new`를 쓰는 다른 화면은 없다(검색 결과: urls.py:8 한 곳).

## 6. 지킬 기능 후보
- 규칙을 모두 지킨 예약은 받고 예약 1건과 알림 1건을 저장한다 (OK)
- 픽업 시각은 영업시간 안, 마감 30분 전까지 (RP2)
- 픽업은 지금부터 2시간 뒤부터 (RP3)
- 픽업 날짜는 오늘부터 7일 이내 (RP4)
- 한 번에 1~10개 (RP5)
- 같은 날 합계가 한도를 넘으면 남은 수량을 안내하고 거절 (RP6) ★
- 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 (PRIO) ★
- **체크리스트에 없는 영향 기능**: 「예약 현황」 표의 날짜별 합계 · 한도 초과 표시 — `notes/keep-3.md`에 ★ 줄로 더해 테스트로 지켜야 한다.

## 7. 주의
- 하루 범위 필터를 `pickup_at__date`로 할지 서울 자정 경계로 할지는 4단계에서 정한다. TIME_ZONE=Asia/Seoul · USE_TZ=True(settings.py:59,61)다. 08:00 서울 예약은 UTC로는 전날이라, UTC 날짜로 묶으면 틀린다(status.py의 주석이 같은 경고를 한다). 직접 돌려 확인한 것은 아니므로 「추측」이다.
