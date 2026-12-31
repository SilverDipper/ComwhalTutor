# 컴활 튜터 Mobile — 1.0.0-rc1 (개발 중)

Windows 학습 앱과 동일한 채점 규칙을 공유하는 Android용 가벼운 오프라인 복습 앱입니다. 연습 문제, CBT 모의시험, 암기 카드, OX, 오답 복습, 태블릿 대응 기능을 개발 중입니다. 정식 출시판이나 스토어 배포 앱이 아닙니다.

Android 8.0(API 26) 이상, JDK 17, Android SDK 35, Build Tools 35.0.0, Gradle 8.10.2가 필요합니다.

## 빌드

PC 프로젝트 루트에서 Android의 공개 자체 문제 자료를 다시 생성할 수 있습니다.

    .\.venv\Scripts\python.exe -B -m tools.mobile

Android Studio에서 android 폴더를 열거나, Gradle 8.10.2를 설치하고 JAVA_HOME 및 ANDROID_HOME을 설정한 뒤 실행합니다.

    gradle -p android assembleDebug testDebugUnitTest lintDebug

Wrapper JAR는 source-only 저장소에 미포함입니다. 필요하면 공식 Gradle 설치본에서 android 폴더의 wrapper를 다시 생성할 수 있습니다.

    gradle -p android wrapper --gradle-version 8.10.2

기본 APK에는 자체 문제 및 암기 카드만 내장됩니다. 개인 기출자료를 위한 CWT import 기능은 별도 사용자 제공 자료만 사용합니다. 개인 데이터 파일, 실제 시험 원본, 서명 키 및 생성 APK는 저장소에 넣지 마십시오.

## 상태

- 앱 빌드 및 PC/Android 채점 규칙 일치 검증을 위한 테스트 포함
- 공개된 기본 퀴즈/암기 자료는 자체 제작 데이터
- 개인 자료 의존 테스트는 데이터가 없으면 생략
- RC1은 개발 중이며 실제 다양한 Android 기기에서의 검증은 진행 중

[데이터 스키마](SCHEMA.md) · [프로젝트 소스 라이선스](../LICENSE) · [외부 의존성 및 데이터 안내](../NOTICE.md)
