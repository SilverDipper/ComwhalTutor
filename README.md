# 컴활 튜터 / Comwhal Tutor

컴퓨터활용능력 2급 필기 시험을 준비하며 만든 오프라인 학습 앱입니다. PC의 개념 학습과 시험·오답 분석을 기반으로 Android에서도 간편하게 복습할 수 있도록 개발하고 있습니다. OpenAI Codex의 도움을 받아 개발했으며, 실제 사용과 테스트를 통해 개선했습니다.

| 플랫폼 | 버전 | 상태 |
| --- | --- | --- |
| Windows | 1.0 | 완성판 |
| Android | 1.0.0-rc1 | 개발 중인 테스트 버전 |

## 주요 기능

- Windows: 개념 교재 22개 단원, 자체 연습문제, 40문항 CBT 모의시험, 채점·오답 분석, 취약 단원 복습 및 학습 계획
- Android: 간단한 문제 풀이와 CBT, 암기 카드·OX 복습, 로컬 학습기록, 스마트폰·태블릿 화면 대응
- 오프라인 학습 및 SQLite 기반 학습기록 (서버나 외부 AI API 불필요)

공개 저장소에는 직접 작성한 소스, 자체 연습자료와 빌드 도구만 포함합니다. 기출문제 원본 및 외부 해설·이미지, 개인 학습기록, 서명 키, APK/EXE와 외부 라이브러리 바이너리는 제외했습니다. 공개판의 문항 수는 개인 설치본과 다를 수 있습니다. 공식 기관이 만든 시험 앱이 아니며 2027 예상문제는 자체 제작 자료입니다.

## Windows: 소스로 실행

Python 3.12 및 Windows 환경을 권장합니다.

    python -m venv .venv
    .\.venv\Scripts\python -m pip install -r requirements.txt
    .\.venv\Scripts\python -B app.py

SUITE 글꼴은 [SUNN의 공식 배포처](https://sun.fo/suite/)에서 원본 TTF를 받아 assets/fonts/에 넣으면 동일한 UI 및 글꼴 관련 테스트를 재현할 수 있습니다. 폰트 미설치 시 시스템 폰트가 사용됩니다. Windows 실행 파일 빌드는 PyInstaller를 별도로 설치한 뒤 아래 명령으로 진행합니다.

    .\.venv\Scripts\python -m pip install pyinstaller
    .\.venv\Scripts\python -m PyInstaller ComwhalTutor.spec

개인 기출문제 파일 없이도 자체 문제 기반 학습을 지원합니다. 외부 기출문제 자료는 공유하지 않습니다.

## Android: 개발 버전

[android/README.md](android/README.md)에서 실행 환경, 빌드·테스트 방법과 개발 상태를 확인할 수 있습니다. Android 8.0+ 대상, JDK 17 및 Android SDK 35, Gradle 8.10.2가 필요합니다.

## 검증 및 라이선스

PC 1.0에서 완성된 학습 기능을 확인했으며, Android 1.0.0-rc1은 테스트 빌드로 공개합니다. 공개 소스는 개인 자료가 없는 독립된 저장소로 구성했습니다. 공개용 Windows 소스로 테스트 79개 실행: 66개 통과, 개인 자료/로컬 증빙 관련 13개 생략. Android 공개 데이터 144개 연습문제와 205개 암기·OX 항목 재생성 및 기존 RC1 APK 자료 일치 검증 완료. 개발 환경의 RC1 에뮬레이터 검증에서 자동 테스트 14개 통과, Lint 오류 0개(경고 4개). 실제 Android 기기에서의 추가 검증 및 정식 서명·배포는 남아 있습니다.

[AGPL-3.0-only](LICENSE)로 공개합니다. 외부 라이브러리와 폰트의 별도 라이선스 및 자료 출처는 [NOTICE.md](NOTICE.md)를 참고하세요.
