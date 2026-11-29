# M & NCD — 추억의 도스 유틸리티 (Python 판)

1990년대 초에 널리 쓰던 두 프로그램을 지금의 Windows 터미널에서 다시 써 볼 수 있게 만든 것입니다.

- **M**: Mdir 스타일 파일 관리자. 파란 화면, 3단 파일 목록, 확장자별 색깔
- **NCD**: Norton Change Directory 스타일의 디렉터리 트리 이동기
- **YANG**: 두 개를 한 화면에. 왼쪽 70% 는 NCD 트리, 오른쪽 30% 는 그 디렉터리의 파일 목록(M 스타일)

세 프로그램 모두 끝나면 **셸의 현재 디렉터리가 실제로 바뀝니다** (cmd, PowerShell 둘 다).

화면은 터미널 창 전체를 채우고, 창 크기를 바꾸면 따라갑니다. 창이 넓으면 파일 목록 칸 수가 늘어납니다
(154칸 이상이면 4칸, 192칸 이상이면 5칸). 옛날 그대로의 80x25 화면을 원하면 `m --classic`, `ncd --classic`.
글자 자체를 키우려면 Windows Terminal 에서 `Ctrl` + `+` (또는 `Ctrl` + 마우스 휠).

## 설치

Python 3.12 이상만 있으면 되고, 따로 설치할 패키지는 없습니다.
이 폴더를 PATH 에 추가하면 어디서든 `m`, `ncd` 로 실행할 수 있습니다.

```powershell
# 사용자 PATH 에 추가 (새 터미널부터 적용)
[Environment]::SetEnvironmentVariable("PATH", "C:\claude_test\dos_utility;" + [Environment]::GetEnvironmentVariable("PATH", "User"), "User")
```

PowerShell 에서 스크립트 실행이 막혀 있다면 한 번만:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

> cmd 에서는 `m.bat` / `ncd.bat` / `yang.bat`, PowerShell 에서는 `.ps1` 쪽이 자동으로 쓰입니다.
> `python m.py` 처럼 직접 실행해도 되지만, 그때는 끝난 뒤 디렉터리가 바뀌지 않습니다.

## 실행 파일 (Windows / macOS)

Python 없이 돌아가는 실행 파일을 프로그램마다 하나씩 만들 수 있습니다.

| OS | 만드는 법 | 결과 |
|---|---|---|
| Windows | `python build.py` | `dist\windows\m.exe`, `ncd.exe`, `yang.exe` |
| macOS | Mac 에서 `python3 build.py` | `dist/mac/m`, `ncd`, `yang` |

- PyInstaller 는 **지금 쓰는 OS 용만** 만들 수 있어서, macOS 용은 Mac 에서 만들어야 합니다.
  Mac 에는 Python 3.12 이상이 필요합니다 (python.org 설치 파일 또는 `brew install python`).
  이 폴더를 통째로 Mac 에 복사한 뒤 `python3 build.py` 를 실행하면 PyInstaller 도 알아서 설치합니다.
  Mac 에서 만들면 그 Mac 의 CPU(Apple 실리콘 / 인텔) 용으로 만들어집니다.
- 실행 파일 세 개는 같은 폴더에 두고, 그 폴더에서 한 번만 다음을 실행하세요.
  그러면 셸 설정(PowerShell 프로필, 또는 macOS 의 `~/.zshrc`)에 함수가 들어가서,
  프로그램이 끝난 뒤 **셸도 그 디렉터리로 이동**합니다.

  ```
  yang --install        (Windows:  .\yang.exe --install,  macOS:  ./yang --install)
  yang --uninstall      (뺄 때)
  ```

  `--install` 없이 실행 파일을 바로 실행해도 프로그램은 다 쓸 수 있고, 끝난 뒤 셸 디렉터리만 그대로입니다.
  (cmd.exe 에서는 함수가 없으므로 디렉터리 이동은 위의 `m.bat` 방식만 됩니다.)
- Windows 의 **스마트 앱 컨트롤**이 켜져 있으면, 서명이 없는 새 실행 파일을 처음에 막을 수 있습니다
  ("애플리케이션 제어 정책에서 이 파일을 차단했습니다"). 잠시 뒤 다시 실행하면 풀리는 경우가 많습니다.
- macOS 에서 다른 Mac 이 만든 파일을 받았다면 "확인되지 않은 개발자" 경고가 날 수 있습니다.
  그때는 `xattr -d com.apple.quarantine m ncd yang` 후 실행하세요. (그 Mac 에서 직접 만든 파일은 괜찮습니다.)
- macOS 에서 NCD 트리는 `/` 전체를 검색합니다 (다른 볼륨 `/Volumes`, 시스템 볼륨 중복 경로는 건너뜀).
  처음 한 번은 시간이 좀 걸리고, 캐시는 `~/Library/Caches/dosutil` 에 저장됩니다.
  삭제는 `~/.Trash`(휴지통)로, 파일 열기는 `open`, 편집은 `EDITOR` 또는 `nano` 를 씁니다.
  Finder 에서 숨긴 파일과 점(.)으로 시작하는 파일은 숨김 파일로 칩니다 (H 로 보이기).

## M 사용법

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
| V / F3, E / F4 | 보기 (텍스트·16진수), 편집 (`EDITOR` 환경변수, 없으면 메모장) |
| L / F2 | 드라이브 바꾸기 |
| T / F9 | NCD 트리 화면으로 디렉터리 이동 |
| `/`, N | 이름 찾기, 다음 찾기 |
| `:` | 도스 명령 실행 (`cd`, `d:` 는 M 안에서 처리) |
| S, H | 정렬 바꾸기(이름/확장자/크기/시간), 숨김 파일 보이기 |
| Q / Esc / F10 | 끝내기 — 셸이 그 디렉터리로 이동 |
| X | 끝내기 — 원래 디렉터리 그대로 |
| F1 | 도움말 |

한글 입력 상태에서 명령키를 눌러도 됩니다 (예: `ㅊ` → C).

파일 종류별 색깔 (M, YANG 파일 창 공통):

| 종류 | 색 | 예 |
|---|---|---|
| 디렉터리 | 흰색 | |
| 실행 파일 | 핑크색 (밝은 자홍) | exe com msi bat cmd |
| 배치·스크립트 | 초록색 | ps1 sh vbs reg |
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
| 그 밖 | 밝은 회색 | |

## YANG 사용법

`yang` 또는 `yang 경로` (`--classic` 도 됩니다)

왼쪽 트리에서 커서를 움직이면 오른쪽 파일 창이 그 디렉터리를 바로 보여 줍니다.
**Tab** 으로 트리 창 ↔ 파일 창을 오갑니다. 초점이 있는 창은 **테두리가 노란 겹선(═)** 으로 바뀌고 커서 막대와 창 제목이 노란색으로 반전됩니다. 다른 창은 회색 홑선(─) 테두리에 회색 커서입니다.

- 트리 창: NCD 트리 화면과 같은 키 (Space/Enter 펼치기·접기, ↑↓ 같은 깊이, 글자 입력 = 빠른 찾기,
  F2 다시 검색, F6 이름, F7 새 디렉터리, F8 빈 디렉터리 삭제). 빠른 찾기 중의 Tab 은 다음 후보.
- 파일 창: M 과 같은 키 (Enter 들어가기/실행/열기, BkSp 상위, C/F5 복사, M/F6 이동, R 이름, D/F8 삭제,
  K/F7 새 디렉터리, V/F3 보기, E/F4 편집, Space 선택, L/F2 드라이브, `/` 찾기, `:` 도스 명령, S 정렬, H 숨김).
  파일 창에서 디렉터리에 들어가거나 나오면 트리 커서도 따라갑니다.
- 끝내기: **Esc** (두 창 모두) = 셸이 그 디렉터리로 이동, **F10** = 제자리로 (파일 창에서는 Q 이동, X 제자리도 됨)
- 마우스: 클릭 = 고르기 + 그 창으로 초점, 휠 = 위/아래,
  트리 더블클릭 = 그 디렉터리의 파일 창으로, 파일 더블클릭 = 열기/들어가기
- F1: 도움말

## NCD 사용법

| 명령 | 기능 |
|---|---|
| `ncd` | 트리 화면 |
| `ncd 이름` | 이름이 맞는 디렉터리로 바로 이동. 다시 실행하면 다음 후보로 |
| `ncd games\doom` | 경로 조각으로 찾기 |
| `ncd d:` | D 드라이브 트리 화면 |
| `ncd /r` | 현재 드라이브 트리 다시 검색 |

이름 찾기 순서: 이름이 똑같은 것 → 앞부분이 같은 것 → 이름에 들어 있는 것.

트리 화면에서:

처음에는 루트와 현재 디렉터리까지의 경로만 펼쳐져 있고, 나머지는 접혀 있습니다.
접힌 디렉터리에는 이름 뒤에 노란 `+` 가 붙습니다.

- **Space, Enter**: 서브트리 펼치기 ↔ 접기 (펼치고 접는 건 이 두 키로만)
- **Esc**: 나가면서 커서 위치의 디렉터리로 이동, **F10**: 이동하지 않고 끝내기
- ↑↓: 같은 깊이(레벨)의 보이는 디렉터리 사이에서 이동, PgUp/PgDn/End 도 같은 깊이 안에서
- →: 보이는 첫째 자식으로, ←: 부모로 (둘 다 펼치거나 접지 않음)
- 마우스: 클릭 = 고르기, 더블클릭 = 그 디렉터리로 이동, 휠 = 위/아래
- 글자를 입력하면 빠른 찾기 (접힌 곳까지 찾아서 보이게 펼쳐 줌), Tab: 다음 후보, BkSp: 한 글자 지우기
- F2: 다시 검색, F6: 이름 바꾸기, F7: 새 디렉터리, F8: 빈 디렉터리 삭제

트리 화면이 떠 있는 동안에는 마우스를 프로그램이 쓰므로, 화면 글자를 드래그로 복사하려면 `Shift` 를 누른 채 드래그하세요.

### 트리 캐시 (TREEINFO.NCD)

원래 NCD 처럼 처음 한 번 드라이브 전체를 읽어서 저장해 두고 다음부터는 바로 씁니다.
저장 위치: `%LOCALAPPDATA%\dosutil\treeinfo_<드라이브>.ncd`

M 이나 NCD 안에서 디렉터리를 만들고, 지우고, 이름을 바꾸면 캐시도 함께 고쳐집니다.
다른 프로그램으로 바꾼 것은 `ncd /r` 또는 트리 화면의 F2 로 다시 검색하세요.
정션과 심볼릭 링크는 따라가지 않습니다.

## 구성

```
m.py, ncd.py, yang.py  진입점
*.bat                cmd 용 래퍼 (끝난 뒤 cd)
*.ps1                PowerShell 용 래퍼
dosutil/
  term.py            화면 버퍼(80x25), 색, 키 입력, 한글 폭 계산
  dialogs.py         메시지·확인·입력·목록 대화상자
  fs.py              파일 목록, 복사/이동/삭제, 드라이브
  tree.py            디렉터리 트리 검색·캐시·배치·찾기
  ncd_ui.py          NCD 트리 화면
  mdir.py            M 화면
  yang.py            YANG 화면 (트리 + 파일 창)
  viewer.py          파일 보기
build.py             실행 파일 만들기 (PyInstaller)
tests/test_core.py   python -m unittest tests.test_core
```

Windows Terminal 에서 쓰는 것을 권합니다. 옛 콘솔(conhost)에서 한글 글꼴을 쓰면 선 문자가 두 칸으로 보여 화면이 어긋날 수 있습니다.
