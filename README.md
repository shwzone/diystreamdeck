# DIY Stream Deck

[![test](https://github.com/shwzone/diystreamdeck/actions/workflows/test.yml/badge.svg)](https://github.com/shwzone/diystreamdeck/actions/workflows/test.yml)

화면 한 장 위에 투명 물리 키 8개와 노브 2개를 올린 매크로 컨트롤러. 키마다 아이콘을 띄우고, 누르면 PC에서 프로그램 실행, 단축키, 매크로를 수행한다.

- 기기: ESP32-S3 + 3.5인치 LCD(480×320) + 키 8개 + 로터리 인코더 2개
- PC: 파이썬 상주 프로그램 (키·노브 동작 매핑, 아이콘 전송, 프로필)
- 연결: USB 하나 (전원 + 시리얼)

## 상태

PC 프로그램이 가짜 기기와 통신하는 데까지 동작한다. 펌웨어는 하드웨어와 무관한 부분(패킷 해석, 응답, 아이콘 수신)만 있고 PC에서 테스트한다. 실제 보드에서는 아직 돌려 보지 않았고, 회로는 시작 전이다.

## 문서

| 문서 | 내용 |
|---|---|
| [docs/requirements.md](docs/requirements.md) | 요구사항과 v1/v2 범위 |
| [docs/design.md](docs/design.md) | 하드웨어, 기구, 펌웨어, PC 프로그램 구조와 열린 문제 |
| [docs/protocol.md](docs/protocol.md) | 기기와 PC 사이 통신 규칙 (v0 초안) |
| [docs/parts.md](docs/parts.md) | 부품 후보와 예상 비용 |
| [docs/parts-selection.md](docs/parts-selection.md) | 데이터시트로 확인한 부품 선정과 대체품 |

## 폴더

```
docs/            설계 문서
firmware/        ESP32-S3 펌웨어
pc/              PC 상주 프로그램 (파이썬), 가짜 기기 포함
hardware/pcb/    KiCad 회로도와 PCB
hardware/case/   3D 출력용 케이스와 키캡 모델
```

## 진행 순서

1. 프로토콜 확정
2. PC 프로그램 + 가짜 기기 (보드 없이 개발)
3. KiCad 회로도와 PCB 설계
4. 부품 주문 → 화면 띄우기 → 키와 노브 → 프로토콜 연결
5. 케이스 출력, 조립

## PC 프로그램 실행

[uv](https://docs.astral.sh/uv/)가 필요하다. 파이썬과 의존성은 uv가 맞춰 준다.

```
cd pc
uv run python -m deck --fake
```

| 옵션 | 내용 |
|---|---|
| `--fake` | 보드 없이 가짜 기기로 실행. 화면의 기기 그림에서 키를 두 번 클릭하면 눌림, 노브 위에서 휠을 굴리면 돌리기 |
| `--fake-c` | 가짜 기기 자리에 C로 빌드한 펌웨어 코어를 쓴다. 먼저 `firmware`에서 `make`를 돌려야 한다 |
| `--port COM5` | 시리얼 포트 지정. 없으면 자동으로 찾는다 |
| `--config 경로` | 설정 파일 위치. 기본값은 `%APPDATA%\diystreamdeck\config.json` |
| `--hidden` | 창을 띄우지 않고 트레이로 시작 |

창을 닫으면 트레이로 내려가고 프로그램은 계속 돈다. 끝내려면 트레이 아이콘을 우클릭해서 종료를 누른다.

테스트는 `uv run python -m unittest`로 돌린다.

## 펌웨어 테스트

`firmware/core`는 보드 없이 PC에서 빌드한다. gcc와 make가 필요하다. 윈도우에서는 WSL에서 돌린다.

```
cd firmware
make
```

`make`는 테스트를 돌리고 `build/deck_host`를 만든다. `deck_host`는 펌웨어 코어를 PC에서 돌리는 프로그램으로, 표준 입출력으로 시리얼 바이트와 키·화면 상태를 주고받는다. 이 파일이 있으면 PC 프로그램 테스트가 파이썬 가짜 기기에 쓰는 것과 같은 테스트를 C 코드에도 돌린다.

## 커밋 규칙

```
<종류>(<범위>): <한국어 요약>
```

| 종류 | 쓰는 때 |
|---|---|
| `feat` | 기능 추가 |
| `fix` | 버그 수정 |
| `docs` | 문서 |
| `refactor` | 동작이 그대로인 코드 정리 |
| `test` | 테스트 |
| `chore` | 설정, 빌드, 의존성 |

| 범위 | 대상 |
|---|---|
| `fw` | 펌웨어 |
| `pc` | PC 프로그램 |
| `pcb` | 회로, PCB |
| `case` | 케이스, 키캡 |
| 없음 | 문서, 저장소 전체 |

- 커밋 하나에는 범위 하나만 담는다.
- 프로토콜을 바꾸면 `docs/protocol.md`를 같은 커밋에 넣는다.
- 브랜치는 `main` 하나를 쓴다.

예: `feat(pc): 가짜 기기 추가`, `fix(fw): 인코더 반대 방향 튐 수정`, `docs: 부품 선정 결과 추가`
