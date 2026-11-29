# M · NCD · YANG — 추억의 도스 유틸리티

1990년대 초 도스 시절에 널리 쓰던 파일 관리 도구들을 지금의 터미널(Windows, macOS)에서 다시 써 볼 수 있게 Python 으로 새로 만든 것입니다.
파란 화면, 겹선 테두리, 확장자별 색깔, 기능키 줄까지 그 시절 느낌 그대로입니다.

| 프로그램 | 하는 일 |
|---|---|
| **M** | Mdir 스타일 파일 관리자 — 여러 단 파일 목록, 복사·이동·삭제·보기·편집 |
| **NCD** | Norton Change Directory 스타일 디렉터리 트리 — 트리에서 고르거나 이름만 쳐서 바로 이동 |
| **YANG** | 둘을 한 화면에 — 왼쪽 70% 는 NCD 트리, 오른쪽 30% 는 그 디렉터리의 파일 목록 |

세 프로그램 모두 끝나면 **셸의 현재 디렉터리가 실제로 그곳으로 바뀝니다.**

```
 YANG  C:\GAMES\DOOM                                         2026-11-29 20:04
┌─ 트리 ─────────────────────────────────────────┐╔═ 파일 ═════════════════╗
│ C:\─┬─DOS+                                     │║ ..             <UP-DIR>║
│     ├─GAMES───┬─DOOM                           │║ DOOM.EXE          5,000║
│     │         └─KEEN+                          │║ DOOM.WAD          9,000║
│     ├─WINDOWS+                                 │║                        ║
│     └─도구+                                    │║                        ║
└────────────────────────────────────────────────┘╚════════════════════════╝
 ..                                                              상위 디렉터리
 파일 2개 14,000 바이트 │ 정렬:이름
Tab트리   F3보기   F4편집   F5복사   F6이동   F7새폴더   F8삭제   Esc이동
```

> 원래 프로그램(Mdir, Norton Change Directory)의 코드나 자료는 쓰지 않았고, 그 사용감을 떠올리며 처음부터 새로 짠 개인 프로젝트입니다. 원저작자와는 관계가 없습니다.

---

## 빠른 시작

[Releases](../../releases/latest) 에서 내 컴퓨터에 맞는 파일을 받습니다. Python 은 없어도 됩니다.

| 파일 | 대상 |
|---|---|
| `dosutil-windows.zip` | Windows 10 / 11 (`m.exe`, `ncd.exe`, `yang.exe`) |
| `dosutil-mac-arm64.tar.gz` | Apple 실리콘 Mac (M1 ~ M4) |
| `dosutil-mac-intel.tar.gz` | 인텔 Mac |

### Windows

1. zip 을 원하는 폴더(예: `C:\Tools\dosutil`)에 풉니다.
2. PowerShell 에서 그 폴더로 가서 한 번만 실행합니다.

   ```powershell
   .\yang.exe --install
   ```

   PowerShell 프로필에 `m`, `ncd`, `yang` 함수가 들어가서, 어디서든 이름만 치면 실행되고 끝난 뒤 그 디렉터리로 이동합니다.
   프로필 실행이 막혀 있다는 오류가 나면 한 번만: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`
3. 새 PowerShell 창을 열고 `yang`, `m`, `ncd` 를 실행합니다.

- **Windows Terminal** 에서 쓰는 것을 권합니다. 옛 콘솔 창에서는 한글 글꼴 때문에 선 문자가 어긋날 수 있습니다.
- **스마트 앱 컨트롤**이 켜져 있으면 서명이 없는 새 실행 파일을 처음에 막을 수 있습니다
  ("애플리케이션 제어 정책에서 이 파일을 차단했습니다"). 잠시 뒤 다시 실행하면 풀리는 경우가 많습니다.

### macOS

```sh
tar -xzf dosutil-mac-arm64.tar.gz           # 인텔 Mac 은 dosutil-mac-intel.tar.gz
xattr -d com.apple.quarantine m ncd yang    # 인터넷에서 받은 파일 표시 지우기 ("확인되지 않은 개발자" 경고 방지)
./yang --install                            # ~/.zshrc 에 m, ncd, yang 함수 넣기
```

새 터미널을 열고 `yang`, `m`, `ncd` 를 실행합니다.
실행 파일은 `--install` 한 그 자리에 그대로 두세요 (옮겼다면 새 자리에서 `--install` 을 다시).

- 기능키(F1~F10)는 터미널 설정에 따라 Mac 의 `fn` 키와 함께 눌러야 할 수 있습니다.
- `--uninstall` 하면 셸 설정에서 다시 뺍니다. `--install` 없이 실행해도 다 쓸 수 있고, 끝난 뒤 셸 디렉터리만 그대로입니다.

---

## 사용법

공통

- 화면은 터미널 창 전체를 채우고, 창이 넓으면 M 의 파일 목록 칸 수가 늘어납니다.
  옛날 그대로의 80x25 화면을 원하면 `--classic` (예: `m --classic`).
- 한글 입력 상태에서 명령키를 눌러도 됩니다 (예: `ㅊ` → C).
- 마우스를 쓸 수 있습니다. 화면 글자를 드래그로 복사하려면 `Shift` 를 누른 채 드래그하세요.

### M — 파일 관리자

`m` 또는 `m 경로`

| 키 | 기능 |
|---|---|
| ↑ ↓ ← → PgUp PgDn Home End | 이동 |
| Enter | 디렉터리 들어가기 / 실행 파일 실행 / 그 밖의 파일은 연결된 프로그램으로 열기 |
| BkSp, `\` | 상위 디렉터리, 루트 |
| Space, Ins | 선택/해제 (`+` 파일 모두 선택, `-` 모두 해제, `*` 뒤집기) |
| C / F5, M / F6 | 복사, 이동 (대상 경로를 물어봄. 덮어쓰기는 Y/N/A) |
| R | 이름 바꾸기 |
| D / F8 / Del | 삭제 (휴지통으로) |
| K / F7 | 새 디렉터리 |
| V / F3, E / F4 | 보기 (텍스트·16진수), 편집 (`EDITOR` 환경변수, 없으면 메모장 / nano) |
| L / F2 | 드라이브(볼륨) 바꾸기 |
| T / F9 | NCD 트리 화면으로 디렉터리 이동 |
| `/`, N | 이름 찾기, 다음 찾기 |
| `:` | 셸 명령 실행 (`cd`, `d:` 는 M 안에서 처리) |
| S, H | 정렬 바꾸기(이름/확장자/크기/시간), 숨김 파일 보이기 |
| Q / Esc / F10 | 끝내기 — 셸이 그 디렉터리로 이동 |
| X | 끝내기 — 원래 디렉터리 그대로 |
| F1 | 도움말 |

파일 종류별 색깔 (M, YANG 파일 창 공통):

| 종류 | 색 | 예 |
|---|---|---|
| 디렉터리 | 흰색 | |
| 실행 파일 | 핑크색 | exe com msi bat cmd, (macOS) 실행 권한이 있는 파일 |
| 스크립트 | 초록색 | ps1 sh vbs reg |
| 압축·디스크 이미지 | 연두색 | zip arj lzh rar 7z iso |
| 그림 | 밝은 빨간색 | png jpg gif bmp pcx svg |
| 음악 | 자주색 | mp3 wav mid flac ogg |
| 동영상 | 빨간색 | mp4 avi mkv mov |
| 텍스트 | 노란색 | txt md log nfo diz |
| 문서 | 갈색 | hwp doc xls ppt pdf |
| 소스 코드 | 하늘색 | py c cpp pas bas asm js |
| 웹·데이터 | 청록색 | html css json xml csv sql |
| 시스템·설정·글꼴 | 밝은 파란색 | dll sys ini cfg dat ttf |
| 숨김 파일 | 회색 | |

### NCD — 디렉터리 트리 이동

| 명령 | 기능 |
|---|---|
| `ncd` | 트리 화면 |
| `ncd 이름` | 이름이 맞는 디렉터리로 바로 이동. 다시 실행하면 다음 후보로 |
| `ncd games\doom` | 경로 조각으로 찾기 (`/` 도 됨) |
| `ncd d:` | (Windows) D 드라이브 트리 화면 |
| `ncd /r` | 지금 드라이브의 트리를 다시 검색 |

이름 찾기 순서: 이름이 똑같은 것 → 앞부분이 같은 것 → 이름에 들어 있는 것.

트리 화면에서는 처음에 루트와 현재 디렉터리까지의 경로만 펼쳐져 있고, 접힌 디렉터리에는 이름 뒤에 노란 `+` 가 붙습니다.

| 키 | 기능 |
|---|---|
| Space, Enter | 서브트리 펼치기 ↔ 접기 |
| ↑ ↓ | 같은 깊이(레벨)의 보이는 디렉터리 사이에서 이동 (PgUp/PgDn/End 도 같은 깊이 안에서) |
| → / ← | 보이는 첫째 자식으로 / 부모로 |
| 글자 입력 | 빠른 찾기 (접힌 곳까지 찾아서 펼쳐 줌). Tab 다음 후보, BkSp 한 글자 지우기 |
| Esc | 끝내기 — 커서 위치의 디렉터리로 이동 |
| F10 | 끝내기 — 이동하지 않음 |
| F2 / F6 / F7 / F8 | 다시 검색 / 이름 바꾸기 / 새 디렉터리 / 빈 디렉터리 삭제 |
| 마우스 | 클릭 = 고르기, 더블클릭 = 그 디렉터리로 이동, 휠 = 위/아래 |

### YANG — 트리 + 파일 목록

`yang` 또는 `yang 경로`

왼쪽 트리에서 커서를 움직이면 오른쪽 파일 창이 그 디렉터리를 바로 보여 줍니다.
**Tab** 으로 트리 창 ↔ 파일 창을 오가고, 초점이 있는 창은 **노란 겹선 테두리**와 노란 커서로 표시됩니다.

| | 키 |
|---|---|
| 트리 창 | NCD 트리 화면과 같은 키 (빠른 찾기 중의 Tab 은 다음 후보) |
| 파일 창 | M 과 같은 키. 디렉터리에 들어가거나 나오면 트리 커서도 따라감 |
| 끝내기 | Esc = 그 디렉터리로 이동, F10 = 제자리 (파일 창에서는 Q, X 도) |
| 마우스 | 클릭 = 고르기 + 그 창으로 초점, 트리 더블클릭 = 그 디렉터리의 파일 창으로, 파일 더블클릭 = 열기 |
| F1 | 도움말 |

### 트리 캐시

원래 NCD 처럼 처음 한 번 드라이브 전체를 읽어서 저장해 두고 다음부터는 바로 씁니다 (Esc 로 중단 가능).
M · NCD · YANG 안에서 디렉터리를 만들고, 지우고, 이름을 바꾸면 캐시도 함께 고쳐집니다.
다른 프로그램으로 바꾼 것은 `ncd /r` 또는 트리 화면의 F2 로 다시 검색하세요. 정션과 심볼릭 링크는 따라가지 않습니다.

| OS | 트리의 뿌리 | 캐시 위치 |
|---|---|---|
| Windows | 드라이브마다 (`C:\`, `D:\` …) | `%LOCALAPPDATA%\dosutil\` |
| macOS | `/` (다른 볼륨은 `/Volumes/이름` 마다 따로) | `~/Library/Caches/dosutil/` |

macOS 에서 `/` 를 검색할 때는 `/Volumes`, `/System/Volumes`, `/dev` 같은 중복·장치 경로를 건너뜁니다.

---

## 소스에서 실행하기

Python 3.12 이상만 있으면 되고, 따로 설치할 패키지는 없습니다.

```sh
git clone https://github.com/jihunyangAI/dos-utility.git
cd dos-utility
python yang.py          # 또는 python m.py, python ncd.py
```

- Windows 에서 이 폴더를 PATH 에 넣으면, cmd 에서는 `m.bat` / `ncd.bat` / `yang.bat`,
  PowerShell 에서는 `m.ps1` / `ncd.ps1` / `yang.ps1` 이 쓰여서 끝난 뒤 디렉터리도 이동합니다.
- `python yang.py --install` 로 셸 함수를 넣어도 됩니다 (macOS 포함).

### 실행 파일 만들기

```sh
python build.py         # → dist/windows/*.exe 또는 dist/mac/*
```

PyInstaller 로 프로그램마다 파일 하나씩 만듭니다 (없으면 알아서 설치). 지금 쓰는 OS 용만 만들어지므로,
세 OS 용을 한꺼번에 만들려면 GitHub Actions(`.github/workflows/build.yml`)를 씁니다.
`main` 에 올리면 Windows · Apple 실리콘 Mac · 인텔 Mac 용이 빌드되고, `v` 로 시작하는 태그를 올리면 릴리스에 붙습니다.

### 테스트

```sh
python -m unittest tests.test_core
```

### 구성

```
m.py, ncd.py, yang.py    진입점
*.bat, *.ps1             소스로 쓸 때의 Windows 셸 래퍼 (끝난 뒤 cd)
build.py                 실행 파일 만들기
dosutil/
  term.py                화면 버퍼, 색, 키·마우스 입력 (Windows 콘솔 API / termios), 한글 폭
  dialogs.py             메시지·확인·입력·목록 대화상자
  fs.py                  파일 목록, 복사/이동/휴지통, 드라이브·볼륨
  tree.py                디렉터리 트리 검색·캐시·배치·찾기
  ncd_ui.py              NCD 트리 화면
  mdir.py                M 화면
  yang.py                YANG 화면
  viewer.py              파일 보기
  shellcd.py             끝난 뒤 셸 디렉터리 바꾸기, --install
tests/test_core.py       단위 테스트
```
