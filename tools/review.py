"""Conservative annotations for the 2027 written exam. Never infer answer keys."""

import hashlib
import json
import re


def signature(q):
    fields = [q.get(k) for k in ("stem", "options", "answer", "pdf", "clips", "pics")]
    return hashlib.sha256(json.dumps(fields, ensure_ascii=False).encode()).hexdigest()


# Match the question first. Only consult choices and source notes for sparse prompts.
TAGS = """
08 악성코드 바이러스|악성|랜섬|트로이|웜바이러스
08 네트워크보안 방화벽|해킹|침입|스푸핑|피싱|스니핑|디도스|공격|정보보안|보안위협
08 인증과암호화 전자서명|암호화|공개키|비밀키|인증서
07 정보윤리 저작권|개인정보|윤리|네티켓
06 인공지능 인공지능|기계학습
01 휴지통 휴지통|삭제한파일
01 바로가기 바로가기아이콘|바로가기파일
01 파일과폴더 파일명|파일이름|확장자|폴더|파일탐색|파일의복사|파일을복사|파일을이동
01 작업표시줄 작업표시줄|시작메뉴|시작단추
01 클립보드 클립보드|화면캡처|printscreen
01 보조프로그램 메모장|그림판|보조프로그램|워드패드|계산기
01 바탕화면 바탕화면|바탕화면의배경
01 창조작 창의|대화상자|바로가기키|단축키|키조합|기능키|바로가기메뉴
02 사용자계정 사용자계정|계정관리
03 프린터종류 레이저프린터|잉크젯프린터|프린터의종류
01 인쇄관리 프린터|스풀|인쇄
02 디스플레이 디스플레이|화면보호|화면해상도
02 장치설정 장치관리자|마우스|키보드|국가및언어|접근성
03 디스크관리 디스크|드라이브최적화|조각모음|포맷|파티션
03 시스템복구 백업|복원|안전모드|부팅|오류해결|문제해결
02 시스템설정 제어판|시스템설정|레지스트리|작업관리자|시스템구성|업데이트
04 전자우편 전자우편|이메일|e-?mail|smtp|pop3|메일주소|메일을
04 IP주소 ipv[46]|ip주소|서브넷|dhcp
04 도메인과URL 도메인|dns|url|인터넷주소
04 통신규약 프로토콜|tcp/ip|ftp|텔넷|telnet|http
04 통신장비 라우터|리피터|브리지|게이트웨이|네트워크장비|통신장비|허브|모뎀
04 웹브라우저 인터넷익스플로러|internetexplorer|브라우저|즐겨찾기|쿠키|웹페이지|검색엔진|인터넷옵션
04 웹문서 html|xml|하이퍼텍스트|홈페이지
05 그래픽표현 그래픽|이미지|비트맵|벡터|jpeg|gif|그림파일|색상|렌더링
05 영상압축 동영상|mpeg|비디오|영상|코덱
05 디지털음향 사운드|음성|오디오|미디(?!어)|midi|mp3|음악
05 디지털기술용어 멀티미디어|디지털카메라|모바일|유비쿼터스|rfid|사물인터넷|가상현실|블루투스|스마트폰
04 네트워크구성 네트워크|정보통신|근거리통신|전송방식|전송매체|무선통신|통신망|통신회선|랜\\(|lan\\b|통신
03 문자코드 유니코드|unicode|ascii|아스키|문자코드|코드체계|한글코드|해밍코드|패리티
03 자료표현 진법|진수|보수표현|데이터단위|바이트|비트|표현방식|표현단위|용량단위|처리속도
03 기억장치 기억장치|메모리|rom\\b|ram\\b|캐시|저장장치|저장매체
03 중앙처리장치 중앙처리|cpu|연산장치|레지스터|제어장치|마이크로프로세서|클럭
03 장치연결 메인보드|주기판|포트|인터페이스|usb|버스|확장슬롯|인터럽트|bios|바이오스|cmos
03 입출력장치 출력장치|입력장치|입출력|모니터|스캐너|주변기기|주변장치|하드웨어
03 프로그래밍 언어|컴파일러|인터프리터|프로그래밍|객체지향
03 소프트웨어분류 소프트웨어|프리웨어|셰어웨어|유틸리티|패치프로그램
03 운영체제 운영체제|운영체계|다중처리|시분할|일괄처리|분산처리|리눅스|유닉스
03 컴퓨터의분류 컴퓨터의분류|세대별|아날로그|컴퓨터세대|슈퍼컴퓨터|컴퓨터의종류|컴퓨터의발전
08 보안관리 보안|비밀번호
04 인터넷서비스 인터넷|웹서비스|서버|온라인
01 탐색기 탐색기|파일검색
22 매크로기록 매크로.{0,8}기록|기록.{0,6}매크로
22 매크로실행 매크로.{0,8}실행|매크로지정
22 매크로와VBA 매크로|visualbasic|vba|컨트롤도구
16 고급필터 고급필터|조건범위
16 자동필터 필터|자동필터
16 유효성검사 유효성|유효한데이터
16 정렬 정렬기준|데이터정렬|자료정렬|오름차순|내림차순|정렬에|정렬을
17 부분합 부분합
16 윤곽설정 윤곽
17 데이터통합 데이터통합|데이터를통합
17 피벗테이블 피벗|피봇
17 목표값찾기 목표값|목표치
17 시나리오 시나리오
17 데이터표 데이터표|데이터테이블|가상분석
19 차트계열 계열|데이터레이블|추세선|보조축
19 차트편집 차트.{0,20}(변경|편집|수정|추가|선택|서식|이동)|범례|눈금선|차트영역
18 차트유형 차트|그래프
21 인쇄미리보기 인쇄미리|미리보기
20 페이지나누기 페이지나누기|페이지구분
20 페이지설정 머리글|바닥글|여백|페이지설정|인쇄제목|인쇄영역|인쇄방향
21 인쇄옵션 인쇄|출력
14 조건부서식 조건부
14 표시형식 표시형식|표시서식|숫자서식|사용자지정서식|표시되는형태
14 셀서식 셀서식|맞춤|서식복사|테두리|서식지정|스타일
11 시트보호 보호|잠금
12 이름정의 참조의대상범위로사용하는이름|이름정의|이름상자|이름관리|이름을정의|범위이름
15 셀참조 절대참조|혼합참조|상대참조|셀참조|참조방식|외부참조|수식을복사
15 수식오류 오류값|오류메시지|에러메시지|#ref|#div|#value|#name|순환참조
15 찾기함수 lookup|index\\(|match\\(|choose\\(
15 조건부계산 (sum|count|average)if
15 논리함수 if\\(|and\\(|or\\(|논리함수
15 통계함수 average|count|rank|large\\(|small\\(|통계함수
15 문자열함수 mid\\(|left\\(|right\\(|문자열함수|텍스트함수|len\\(|replace\\(
15 날짜함수 date\\(|today\\(|weekday|year\\(|날짜함수|시간함수
15 재무함수 pmt|이율|재무함수|이자율
15 수학함수 round|sum\\(|mod\\(|int\\(|수학함수
15 연산순서 연산자|우선순위
15 수식계산 수식|함수|참조|결과값|계산식|계산결과|=
12 자동채우기 채우기|사용자지정목록|연속데이터
12 날짜와시간 날짜|시간데이터
12 데이터입력 입력|데이터형식
13 붙여넣기 붙여넣기|클립보드
13 찾기와바꾸기 찾기|바꾸기
16 텍스트나누기 텍스트나누기
12 메모 메모|윗주
13 범위선택 셀포인터|범위선택|영역을선택|셀을선택
11 시트관리 시트탭|시트를|시트의이름|시트이름|시트그룹
10 저장과열기 저장|확장자|파일형식|파일을열|열기
09 화면보기 틀고정|창나누기|확대|축소
09 명령과단축키 도구모음|메뉴|단축키|바로가기키|기능키|리본|옵션
13 셀편집 삽입|삭제|이동|복사|행높이|열너비|편집|셀범위
""".replace("\\\\", "\\")
RULES = [
    (int(u), name, re.compile(pattern, re.IGNORECASE))
    for u, name, pattern in (line.split() for line in TAGS.splitlines() if line)
]


def compact(text):
    return re.sub(r"\s+", "", text).lower()


def classify(q):
    pc = q["number"] <= 20
    for part in [q["stem"], " ".join(q["options"]), q.get("comment", "")[:150]]:
        s = compact(part)
        for u, name, pattern in RULES:
            if (u <= 8) == pc and pattern.search(s):
                if name == "수식계산":
                    opts = compact(" ".join(q["options"]))
                    for v, term, rx in RULES:
                        if (
                            v == 15
                            and term.endswith(("함수", "계산"))
                            and term != name
                            and len(rx.findall(opts)) >= 2
                        ):
                            return "U15", term
                return (
                    f"U{u:02}",
                    "영상과 음성 형식" if name == "영상과음성형식" else name,
                )
    return None


EXTRA = r"""
05 사물인터넷 사물인터넷|iot\b
05 표본화 표본화|샘플링
04 브라우저쿠키 쿠키
16 텍스트나누기 텍스트나누기
16 중복제거 중복.{0,4}제거
01 바탕화면미리보기 에어로피크|aeropeek
03 장치연결 고선명멀티미디어|hdmi
03 PC사양 노트북의사양
04 웹문서 웹표준|하이퍼텍스트문서
04 인터넷전화 무선통신망을통해음
05 착용형기기 음성과동작인식
15 셀참조 원금.+이율.+곱
17 데이터통합 \[통합\]|통합기능
07 정보사회 정보사회
03 시간단위 연산속도|계산속도|처리시간단위
01 압축파일 압축파일|zip파일
05 무인안내시스템 전시장|키오스크
03 자료단위 자료의크기|자료를크기
03 전원공급 정전|무정전전원
01 명령프롬프트 명령프롬프트|도스창
05 휴대용기기 손바닥위
03 프로그램연결 목적프로그램
04 메시지전송 메신저
03 집적회로 집적회로
03 프로그램갱신 기능향상
08 데이터보호 데이터침해
07 컴퓨터사용과건강 증후군
04 인터넷접속 adsl
03 표시장치 유리판사이
03 사용환경 습도
09 창나누기 창나누기|틀고정
12 하이퍼링크 하이퍼링크
05 영상과음성형식 동영상을위한파일형식
03 디스크인터페이스 디스크의인터페이스
13 행과열숨기기 숨겨져
13 범위선택 범위를지정
14 표시형식 사용자정의|지정된서식
"""
RULES[:0] = [
    (int(u), name, re.compile(pattern, re.IGNORECASE))
    for u, name, pattern in (line.split() for line in EXTRA.splitlines() if line)
]


def compatibility(q):
    if q.get("disputed"):
        return (
            "정답 주의",
            "제공처 정답으로 채점하되 취약점 분석과 혼합 모의시험에서는 뺐습니다. 보기별 설명을 함께 읽어 보세요.",
        )
    if q.get("unclassified"):
        return "범위 재확인", "단원을 특정하기 어려워 과목 안에서 임시로 분류했습니다."
    s = compact(q["stem"] + " ".join(q["options"]))
    u = int(q["unit"][1:])
    if re.search(
        r"windows(98|95|xp|vista|7|2000|me(?!dia))|윈도우(98|95|xp|7)|internetexplorer|인터넷익스플로러|엑셀200[03]|차트마법사|도스창|플로피|하이퍼터미널",
        s,
    ):
        return (
            "구버전",
            "예전 프로그램이나 장치에 관한 문제입니다. 당시 메뉴 경로까지 암기할 필요는 없습니다.",
        )
    # Match concepts only. A term in an incorrect option cannot establish coverage.
    if u == 5 and q.get("detail") in {
        "모핑",
        "렌더링",
        "앨리어싱",
        "안티앨리어싱",
        "사물 인터넷",
        "가상 현실",
        "웨어러블 기기",
        "착용형기기",
        "AR·VR",
        "WAV와 MIDI",
    }:
        topic = (
            "ICT 융합"
            if q["detail"]
            in {"사물 인터넷", "가상 현실", "웨어러블 기기", "착용형기기", "AR·VR"}
            else "멀티미디어"
        )
        return (
            "개념 복습",
            f"2027년 {topic} 관련 용어와 연결됩니다. 용어를 사례와 짝지어 보세요.",
        )
    if u in (1, 2) or re.search(r"윈도우|windows(?!media)|제어판|작업표시줄", s):
        return (
            "버전 주의",
            "Windows 11을 기준으로 공부하세요. 설정 위치나 지원 기능이 달라졌을 수 있습니다.",
        )
    if u == 5 or re.search(
        "저작권법|법률|처벌|정보통신망법|모뎀|isdn|adsl|집적회로|vdt증후군", s
    ):
        return (
            "범위 재확인",
            "디지털 기술은 용어의 뜻을 중심으로 복습하세요. 과거의 세부 규격과 기능은 출제 범위를 다시 확인하세요."
            if u == 5
            else "예전 기술이나 제도에 관한 세부 사항은 최신 출제기준과 비교해 보세요.",
        )
    if u >= 9 and (
        u in (9, 10, 11, 19, 20, 21, 22)
        or re.search(
            "메뉴|탭에서|도구모음|대화상자|단축키|리본|마법사|xls파일|엑셀20|excel20|아이콘",
            s,
        )
    ):
        return (
            "버전 주의",
            "Excel 2021에서 같은 작업을 어떻게 하는지 확인하세요. 예전 화면과 메뉴가 다를 수 있습니다.",
        )
    return (
        "개념 복습",
        "단원과 연결되는 원리를 연습해 보세요. 2027년 출제 여부나 정답을 보증하는 표시는 아닙니다.",
    )


def annotate(bank, notes):
    missing = set(notes) - {q["id"] for q in bank}
    if missing:
        raise ValueError(f"보충 해설 대상 누락 {sorted(missing)[:3]}")
    for q in bank:
        k = q["id"]
        if k in notes:
            note = notes[k]
            if signature(q) != note["signature"]:
                raise ValueError(f"{k} 원문 변경, 해설 재검토 필요")
            for field in ("unit", "detail", "feedback", "disputed"):
                q[field] = note[field]
            if len(q["feedback"]) != 4 or not all(x.strip() for x in q["feedback"]):
                raise ValueError(k)
        elif not q.get("feedback"):
            tag = classify(q)
            if tag:
                q["unit"], q["detail"] = tag
            else:
                q["unclassified"] = True
        if (int(q["unit"][1:]) <= 8) != (q["number"] <= 20):
            raise ValueError(k)
        q["compat"], q["caution"] = compatibility(q)
