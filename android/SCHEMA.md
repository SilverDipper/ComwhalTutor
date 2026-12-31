# 콘텐츠와 기록

## 콘텐츠 1.0-1

기본 assets/base.json과 memory.json은 UTF-8 JSON입니다. 최상위 schema는 정수 1, version은 1.0-1, items는 문항 배열입니다. rules.json은 Windows profile의 revision, subjects, planned_split, seconds, 점수 경계와 mix 비율 및 단원명을 담습니다.

각 문항은 id, group, unit, subject, stem, kind, version, ids, options, answer, feedback, detail, compat, eligible을 사용합니다. version은 변환 시점 문항 내용의 SHA-256입니다. ids, options, feedback은 같은 순서이고 answer는 보기 ID입니다. 별도 회차에는 round, number, disputed, caution, comment와 media가 추가될 수 있습니다. media의 6개 배열은 순서대로 본문, 보기 1~4, 해설의 PNG 해시입니다. PDF 전체를 넣지 않고 Windows clips 및 solution 영역을 각각 4배로 렌더링합니다. 그림이 필요 없는 항목은 빈 배열입니다. 카드와 OX는 보기가 두 개이며 detail에 풀이가 있습니다. 암기 자료는 교재 파일명을 compat에 보존합니다.

## 개인 파일 CWT1

ASCII CWT1 뒤에 JSON 블록 하나와 참조된 고유 PNG 블록을 해시 오름차순으로 둡니다. 블록은 big-endian 4바이트 길이, 32바이트 SHA-256, 원본 바이트 순서입니다. 경로 및 압축 해제 단계가 없습니다. 해시는 우발적 손상 검사용입니다. 신뢰하는 본인 PC에서 생성한 파일만 여세요. 암호화나 발행자 인증은 제공하지 않습니다.

JSON 16 MB, 1~4,000문항, PNG당 1.5 MB 및 800만 화소, 전체 PNG 350 MB까지 허용합니다. 스키마, 필수 값, 중복, 단원과 과목, 회차·문항 번호, 보기와 정답, 자료 참조, PNG 디코딩, 후행 데이터까지 검사합니다. 실패 시 트랜잭션을 취소합니다. 성공 시 개인 목록만 교체하며 과거 스냅샷이 참조할 수 있는 기존 이미지는 유지합니다.

## SQLite mobile.db

버전 1은 sessions(id, started, ended, snapshot), 버전 2는 personal(id, item), images(hash, bytes)를 추가합니다. 기존 sessions를 삭제하지 않습니다. id는 세션 UUID, 시각은 Unix epoch 밀리초, ended=0은 진행 중입니다. snapshot에 문항과 보기 순서, 버전, 답안, 응답 시각, 플래그, 카드 공개 상태, 위치, 시험 규칙, 마감 및 결과를 저장합니다. 이미 종료된 행은 다시 쓰지 않습니다. 개인 목록과 이미지는 학습 이력과 분리됩니다. 앱 데이터 삭제 전에는 기록이 유지되며 데이터가 누적되면 사용 공간이 늘어납니다.
