# MimiJi

일본어, 한국어, 영어 영상에서 이 세 언어 중 다른 언어의 자막을 만드는 Windows 데스크톱 앱입니다.
음성 인식(전사)은 내 PC의 GPU에서 처리하고, 번역은 내가 구독 중인 ChatGPT(Codex CLI) 또는
Claude(Claude Code) 계정으로 합니다. API 키를 쓰지 않으며, 앱은 로그인 정보를 저장하지 않습니다.

*MimiJi is a Windows desktop app that makes subtitles between Japanese, Korean and English video
(all six directions). The interface is available in Korean and Japanese. Speech is transcribed
locally with faster-whisper large-v3 on your NVIDIA GPU; translation runs through the official
Codex CLI (ChatGPT subscription) or Claude Code (Claude subscription) you are already signed in
to. No API keys, no server, nothing uploaded except the transcript text you send to the
translation model.*

> [!IMPORTANT]
> **사회상규상 문제의 소지가 높은 번역문의 경우 번역이 생략될 가능성이 높습니다.**
> 번역 모델이 번역 제공을 거절한 대사는 자막에서 빠지며, 앱은 그 대사를 다시 요청하거나 검토
> 목록에 올리지 않습니다. 거절된 대사는 제외 목록(TSV)에 남고 작업 결과 보고에 개수가 적힙니다.
>
> *Dialogue that is likely to be objectionable under generally accepted social norms may well be left
> untranslated. A line the model refuses to translate is left out of the subtitles; the app does not
> ask for it again.*

## 무엇을 하나요

- 영상 → 전사(30초 구간 체크포인트, 끊겨도 이어하기) → 번역 → SRT 자막과 작업 보고서.
- 새 작업 화면에서 원본 언어와 자막 언어를 각각 일본어·한국어·영어 중에서 고릅니다. 한쪽에서
  다른 쪽 언어를 고르면 두 언어가 서로 바뀝니다. 일본어↔한국어는 오래 써 온 방향이고, 영어가 들어간
  네 방향은 0.11.0에서 추가되어 실제 영상으로 품질을 재는 작업이 아직 남아 있습니다.
- 새 작업 화면에 영상을 끌어 놓거나 파일 선택 창에서 여러 영상을 선택하면 작업 큐에 바로 추가합니다.
  파일을 하나 선택하면 새 작업 폼에 표시됩니다. 큐에는 미완료 작업을 최대 20개 등록할 수 있습니다. 화면의
  번역 설정과 용어 힌트를 모두에 적용하고, 작품 제목과 출력 폴더는 파일마다 자동으로 정합니다(출력
  폴더를 직접 골랐다면 그 폴더를 함께 씁니다). 큐는 "작업 큐"에서 시작합니다.
- 화면 언어는 오른쪽 위 토글로 한국어와 日本語 중에서 고릅니다.
- 용어·고유명사 힌트를 적으면 전사와 번역이 그 표기로 맞춰집니다.
- 음성 감지(VAD)가 배경음이나 큰 목소리에 묻힌 작은 대사를 놓치지 않도록, 전사 결과의 소리 있는
  긴 공백을 찾아 VAD 없이 다시 전사해 살립니다.
- 번역은 줄 번호(raw_id) 단위로 검증합니다. 빠진 줄, 한국어에 남은 일본어, 확신이 낮은 줄은 다시
  요청하고, 끝까지 애매한 줄은 "번역 검토" 화면에서 채택·수정·삭제할 수 있습니다.
- 번역 배치를 여러 개 동시에 보내 시간을 줄입니다(예: 2시간 영상 약 15분, 실측은 영상마다 다름).

## 필요한 것

- Windows 10/11, NVIDIA GPU와 최신 드라이버, CUDA 12 런타임(cuBLAS). GPU가 없으면 CPU 전사를
  직접 고를 수 있지만 매우 느립니다.
- FFmpeg(`ffprobe`가 PATH에 있어야 함)
- 번역 계정: [Codex CLI](https://github.com/openai/codex) + ChatGPT 구독, 또는
  [Claude Code](https://github.com/anthropics/claude-code) + Claude 구독. 번역에는 본인 구독의
  사용량이 쓰입니다.
- 전사 모델 faster-whisper large-v3(약 3.1GB, 첫 실행 진단 화면에서 받습니다)

이 프로젝트는 OpenAI, Anthropic과 관계없는 개인 프로젝트입니다. 자막을 만들 권리가 있는 영상에만
사용하십시오.

## 라이선스

소스 코드는 [MIT 라이선스](LICENSE)입니다. 다만 배포하는 Windows 실행 파일 묶음에는 GPL 구성으로
빌드된 FFmpeg 라이브러리(PyAV 동봉)가 들어 있어, 그 묶음은 GPL-2.0-or-later 조건을 따릅니다.
자세한 내용은 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)를 참고하십시오.

## 버전

현재 버전과 변경 내역은 `CHANGELOG.md`를 참고합니다. 버전은
`src/local_subtitle_tool/_version.py` 한 곳에서만 관리합니다. 이전 이름은 PolyCue(0.3.0~0.7.x),
그 전에는 Local Subtitle Tool(0.2.x까지)이었으며, 처음 실행하면 이전 데이터 폴더의 작업 목록과
설정을 `%LOCALAPPDATA%\MimiJi`로 복사합니다. 내부 Python 패키지 이름은 `local_subtitle_tool`입니다.

## 설계 요약

- 전사는 기본적으로 `faster-whisper large-v3`, `cuda:0`, `float16`을 사용합니다.
- CUDA가 없을 때 자동으로 CPU로 바꾸지 않습니다. 사용자가 CPU를 명시적으로 선택하면
  `large-v3`, `int8`과 자동 계산된 스레드 수로 실행합니다.
- 번역은 기본적으로 ChatGPT 로그인 상태의 Codex CLI와 `gpt-5.6-luna`를 사용합니다.
- Claude Code의 Claude 구독 로그인과 `sonnet`도 선택할 수 있습니다.
- 제공자, 모델, 사고 수준, Standard/Fast 모드는 번역 캐시 지문에 포함됩니다. 설정이나
  일본어 입력, 화자 문맥이 바뀌면 이전 배치를 재사용하지 않습니다. 다만 사용량 한도 또는
  로그인 문제로 중단된 작업에서 사용자가 명시적으로 "설정 바꿔서 이어하기"를 선택하면,
  원래 실행 프로필로 지문을 다시 검증한 완료 배치만 유지하고 남은 배치에 새 설정을 적용합니다.
- 모델이 특정 배치를 명시적으로 거절하면 해당 배치만 보류하고 새 독립 세션으로 다음
  배치를 계속합니다. 보류가 남아 있는 동안 최종 SRT는 생성하지 않습니다.
- 모델이 `review`로 보류한 항목은 같은 제공자·모델로 문맥을 넓혀 소규모 배치, 이어서 단건으로
  자동 보강 번역합니다. 그래도 남은 항목은 `PARTIAL_REVIEW` 상태로 두고 검토 화면에서 다시
  번역하거나 직접 입력합니다. 미해결 항목이 있으면 최종 SRT를 출력 폴더로 내보내지 않습니다.
- 여러 raw_id가 한 자막 큐로 합쳐지면 같은 번역 모델과 실행 프로필로 문장 경계만 다듬고,
  별도 세션의 의미 보존 검증을 모두 통과한 교정문만 최종 SRT에 사용합니다. raw_id별 직접 번역은
  감사와 복구를 위해 그대로 보존하며, 검증 실패·거절·실행 오류 때는 교정 전 초안을 유지합니다.
- 보류된 배치는 사용자가 "보류 배치 다시 요청"을 누르거나 `--retry-held`를 줄 때만 다시
  요청합니다. 거절된 내용을 자동으로 다시 보내거나 다른 제공자로 돌리지 않습니다.
- 모델이 응답 안에서 일부 줄만 거절하면(번역 칸이나 검토 사유에 번역을 제공할 수 없다고 적은 경우)
  그 줄은 최종 제외합니다. 문맥을 바꾸거나 작게 나눠 다시 요청하지 않고 검토 목록에도 올리지
  않습니다. 검토 보강 요청 전체가 거절된 경우도 같습니다. 이전 버전이 저장한 거절 줄도 이어서 할 때
  같게 처리합니다. 문구로 판별하므로, 다른 표현으로 거절하면 검토 항목으로 남을 수 있습니다.
- 앱은 계정 토큰이나 API 키를 직접 저장하지 않습니다.
- Codex는 작업마다 하나의 지속 세션을 사용합니다(`codex exec --json` → `codex exec resume`).
  세션 ID는 대화 ID일 뿐 인증 정보가 아니며 작업 manifest에 저장됩니다. 지속 세션의 대화 기록은
  Codex가 `~/.codex/sessions`에 보관합니다. 거절이 나오면 그 세션을 폐기하고 다음 배치를 새 세션으로
  시작하며, 실행 프로필이 바뀌거나 세션이 길어지면 새 세션으로 교체합니다. 고급 설정에서 끌 수 있습니다.
- 응답에서 일부 raw_id만 틀리면 정상 항목은 보존하고 틀린 raw_id만 다시 요청합니다.
- 번역 응답은 압축 형식입니다. 모델은 번역한 줄의 한국어만 쓰고, 일본어 보정·생략·검토는
  해당 줄만 따로 적습니다. 인식 신뢰도가 낮은 줄은 일본어 보정을 먼저 쓰게 하고, 실제 말이 있는
  줄을 생략하거나 한국어에 일본어 가나·한자를 남기면 그 줄만 다시 요청합니다.
- 요청마다 첫 응답 시간, 토큰 사용량, 세션 정보를 `provider_events.jsonl`과 결과 보고서에 남깁니다.
  Codex CLI가 실제 적용된 service tier를 알려 주지 않으므로 Fast 적용 여부는 "확인 불가"로 표시합니다.
- 전사는 30초 클립별 체크포인트, 번역은 배치별 결과를 보존하여 누락된 구간부터 재개합니다.
- Silero VAD(`min_silence_duration_ms=700`, `speech_pad_ms=150`)를 영상 전체에 적용하고,
  30초 창마다 음성 구간만 원본 오디오 그대로 디코딩합니다. 2초 이하의 짧은 무음은 같은
  구간으로 묶어 타임스탬프를 정확히 유지합니다. 1차 전사가 쓴 줄 사이에 2.5초 이상 공백이 남고
  그 공백에 실제 음량이 있으면 일반 Whisper 디코더로 그 30초 창 전체를 VAD 없이(용어 힌트 없이)
  다시 전사해, 공백 안에서 시작하고 기존 줄과 겹치지 않으며 신뢰도 검증을 통과한 줄만 병합합니다.
  짧은 발화를 건너뛸 수 있는 배치 추론은 이 누락 복구 단계에 사용하지 않습니다.
- 원본 전사는 원본 영상과 전사 정책 지문이 일치할 때만 재사용합니다.
- 미완료 작업은 `%LOCALAPPDATA%\MimiJi\jobs.json`에서 찾습니다. 작업 목록은
  색인만 보관하며 실제 전사·번역 데이터는 각 작업 폴더에 유지합니다.
- 첫 실행에서는 하드웨어, FFmpeg, 전사 패키지, CUDA/CPU 실행 가능 여부, 전사 모델,
  Codex와 Claude 로그인을 자동 진단합니다. 이후에는 환경 진단 화면에서 다시 검사할 수
  있습니다.
- Windows의 `.cmd`와 `.ps1` CLI는 감지된 절대 경로와 적절한 실행기를 사용합니다.
- 전사는 처리한 미디어 시각 기준, 번역은 완료한 배치 기준으로 진행률을 표시합니다.
- 전사·번역 중에는 다른 단계로 이동할 수 없으며 중지 버튼으로 안전하게 중단할 수 있습니다.
- 번역 중지는 실행 중인 CLI 자식 프로세스까지 종료하고 완료된 배치는 재개용으로 보존합니다.
- GUI는 PySide6/QML 기반의 Windows 네이티브 앱입니다. 새 작업 화면에서 영상, 번역 모델,
  사고 수준, 처리 속도와 출력 폴더를 한 번에 설정하고 실행 중 화면에서 전체 진행률,
  단계별 상태, 경과 시간, 예상 잔여 시간과 최근 로그를 확인합니다.
- 작업 데이터와 빌드 결과는 출력 폴더의 `.subtitle_job`에 두고, 검증을 통과한 6개 결과
  파일만 한 묶음으로 출력 폴더에 게시합니다. 이후 실행이 부분 완료·검토 필요·검증 실패로 끝나면
  앱이 게시했던 파일을 `.subtitle_job/superseded`로 옮깁니다(삭제하지 않음).
- 오류는 `%LOCALAPPDATA%\MimiJi\logs\app.log`에 기록합니다.
- Codex/Claude 계정은 고급 설정의 "번역 계정"에서 상태 확인, 로그인·계정 전환, 로그아웃을
  합니다. 새 작업 화면에는 선택한 제공자의 로그인 상태가 표시됩니다. 로그인과 로그아웃은
  공식 CLI(`codex login`/`codex logout`, `claude auth login`/`claude auth logout`)가 처리합니다.
- 전용 GPU가 없을 때는 고급 설정에서 CPU `int8` 전사를 명시적으로 선택할 수 있습니다.
- 화자 분리는 선택 기능입니다. 기본 설치와 전사 결과에는 영향을 주지 않으며, 켜면
  `pyannote/speaker-diarization-community-1`의 화자 구간을 large-v3 단어 타임스탬프와
  연결해 번역 문맥과 큐 경계에 사용합니다. SRT 화자 라벨은 기본적으로 표시하지 않습니다.

## 설치

현재 검증한 권장 Python은 3.14입니다. 다른 지원 버전을 사용하려면 같은 인터프리터에
PyAV, CTranslate2, faster-whisper를 설치해야 합니다.

```powershell
cd local_subtitle_tool
py -3.14 -m pip install -e .
```

## 실행

다음 명령으로 실행합니다.

```powershell
py -3.14 -m local_subtitle_tool gui
```

Windows 실행 파일로 패키징하는 방법은 `packaging/README.md`를 참고합니다.

환경만 확인하려면 다음 명령을 사용합니다.

```powershell
py -3.14 -m local_subtitle_tool diagnose --video "C:\path\video.mp4"
```

전사부터 검증까지 실행하려면 다음과 같이 사용합니다.

```powershell
py -3.14 -m local_subtitle_tool run `
  --video "C:\path\video.mp4" `
  --code "작품 제목" `
  --output "C:\path\작품 제목" `
  --provider codex `
  --model gpt-5.6-luna `
  --reasoning-effort xhigh `
  --speed-mode fast
```

언어 방향은 `--language-pair <원본 언어>-<자막 언어>`로 정합니다. `ja-ko`(기본값), `ko-ja`,
`ja-en`, `en-ja`, `ko-en`, `en-ko`를 쓸 수 있습니다.

`fast`는 Codex CLI에서만 지원합니다. Claude를 선택할 때는 `--speed-mode standard`를
사용해야 합니다.

CUDA를 사용할 수 없는 컴퓨터에서 CPU 전사를 명시적으로 허용하려면 다음 옵션을
추가합니다. CPU 전사는 상당히 느릴 수 있습니다.

```powershell
  --accelerator cpu --compute-type int8
```

## 영어가 들어간 방향

- 같은 영상을 여러 자막 언어로 만들 수 있고, 작업 큐에도 함께 넣을 수 있습니다. 영어가 들어간 방향은
  작업 폴더와 결과 파일 이름에 방향이 붙어(예: `제목_en-ko_final_ko.srt`) 서로의 작업과 결과를
  덮어쓰지 않습니다. 방향마다 전사를 따로 합니다. 일→한과 한→일의 파일 이름은 이전과 같습니다.
- 영어 → 일본어·한국어에서는 고유명사와 약어의 알파벳을 그대로 둘 수 있습니다. 대신 번역되지 않은
  영어로 보이는 줄은 검토 화면으로 보내며, 60초 자동 채택에서 제외합니다. 이름이나 인용문이라면 직접
  채택하면 됩니다. 이 판정은 추정이라 놓치거나 잘못 잡을 수 있습니다. 기본 설정에서는 검토 화면에서
  1분 동안 입력이 없으면 이런 줄도 자막에서 삭제되므로, 영어 영상에서 이름과 인용문을 지키려면 고급
  설정의 **엄밀 검토**를 켜십시오.
- **일반 설정:** 사이드바의 "일반 설정"에서 화면 색 테마(블루 HUD·매트릭스 그린·아이보리·연핑크·화이트·세이지 그린),
  작업이 끝난 뒤 **영상 옆에 자막 복사**(`영상이름.srt` 또는 `영상이름.ko.srt`; 직접 만든 같은 이름의 파일은
  덮어쓰지 않습니다), **기본 출력 폴더**, 완료·확인 필요 **알림음**, 끝난 작업 **자동 정리**(목록에서만 지움),
  데이터·로그 폴더 열기와 **진단 정보 내보내기**(Windows 사용자 폴더는 `%USERPROFILE%`로 가림)를 정합니다.
  바꾸면 바로 저장됩니다.
- **번역 검토 화면의 1분 규칙:** 1분 동안 클릭·입력·선택·스크롤이 없으면 안전한 모델 번역은 채택하고,
  직접 확인이 필요한 항목(모델이 확신하지 못한 줄, 번역이 없는 줄, 보류된 번역 배치의 줄)은 자막에서
  삭제한 뒤 1분 더 기다렸다가 자막을 만듭니다. 고급 설정의 **엄밀 검토**를 켜면 그런 항목을 삭제하지
  않고 직접 처리할 때까지 남겨 둡니다(안전한 번역만 자동 채택).
  검토 화면에서 한 번이라도 조작하면 이 규칙은 멈추고 남은 줄을 그대로 둡니다. "자동 처리 다시 시작"을
  누르면 다시 켜집니다. 입력한 내용은 자동으로 저장합니다.
- 영어 자막은 단어 사이에서 최대 두 줄로 나눕니다. 자막 구간 자체를 쪼개지는 않으므로 긴 대사는 한 줄이
  42자를 넘을 수 있습니다.
- **이전 버전과 함께 쓸 때:** 0.11.0과 이전 버전은 같은 앱 데이터(`%LOCALAPPDATA%\MimiJi`)를
  씁니다. 영어가 들어간 작업을 하나라도 만들면 0.10.1 이전 버전은 이전 작업 목록과 작업 큐를 읽지
  못하고 기존 방향의 작업도 시작하지 못합니다. 되돌아갈 가능성이 있으면 영어 작업을 만들기 전에
  그 폴더의 `jobs.json`과 `queue.json`을 백업해 두십시오. 두 버전을 동시에 실행하지 마십시오.
  0.11.3부터는 창이 하나만 열리지만, 잠금이 없는 이전 버전과 함께 실행되는 것은 막지 못합니다.

## 선택형 화자 분리

화자 분리는 기본 설치에서 제외됩니다. GUI의 `고급 설정`에서 다음 순서로 준비할 수 있습니다.
PyTorch와 관련 런타임이 함께 설치되므로 환경에 따라 수 GB의 디스크 공간이 필요할 수 있습니다.

1. 선택 구성 요소를 설치합니다.
2. [community-1 이용 조건](https://huggingface.co/pyannote/speaker-diarization-community-1)에
   동의합니다.
3. 공식 `hf auth login`으로 로그인합니다. 토큰은 앱이 직접 저장하지 않습니다.
4. `모델 받기`를 눌러 로컬 캐시를 준비합니다.

명령줄에서 선택 구성 요소만 설치하려면 다음 명령을 사용합니다.

```powershell
py -3.14 -m pip install -e ".[diarization]"
```

기본 정렬은 ASR 세그먼트 단위로 화자를 할당합니다. 정밀 정렬은 large-v3가 이미 생성한
단어 타임스탬프에 화자를 연결합니다. 별도의 강제 정렬 모델을 추가로 다운로드하지 않습니다.

CLI에서도 다음 옵션을 사용할 수 있습니다.

```powershell
  --diarization `
  --diarization-speakers 2 `
  --diarization-alignment precise `
  --diarization-device auto
```

## 작업 재개

미완료 작업 목록과 재개 가능 상태는 다음 명령으로 확인합니다.

GUI에서는 번역 사용량 한도 또는 로그인 문제로 중단된 작업에 한해 기존 설정으로 이어가거나
번역 설정을 바꿔서 이어갈 수 있습니다. 자동 제공자 전환은 하지 않으며, 거절 또는
`INVALID_OUTPUT`으로 보류된 배치는 설정을 바꿔도 자동으로 다시 요청하지 않습니다.

```powershell
py -3.14 -m local_subtitle_tool jobs
py -3.14 -m local_subtitle_tool inspect-job <JOB_ID>
py -3.14 -m local_subtitle_tool resume <JOB_ID>
```

목록에서만 제거하려면 다음 명령을 사용합니다. 영상, 출력물, 체크포인트는 삭제하지 않습니다.

```powershell
py -3.14 -m local_subtitle_tool remove-job <JOB_ID>
```

## 인증

GUI의 로그인 버튼은 다음 공식 명령을 별도 콘솔에서 실행합니다.

- Codex: `codex login`
- Claude: `claude auth login`

로그인 이후에는 각각 `codex login status`, `claude auth status --json`으로 상태만 확인합니다.

도구는 구독 범위 사용을 보장하기 위해 다음 상태만 허용합니다.

- Codex: 상태 문구에 `ChatGPT` 로그인이 명시되어 있어야 합니다.
- Claude: `authMethod`가 `claude.ai`여야 합니다.
- `OPENAI_API_KEY` 또는 `ANTHROPIC_API_KEY`가 설정되어 있으면 별도 API 과금 위험 때문에
  해당 제공자의 번역을 시작하지 않습니다.

지정 모델을 사용할 수 없을 때 다른 모델로 자동 대체하지 않습니다.

## 제3자 구성 요소

- [faster-whisper](https://github.com/SYSTRAN/faster-whisper) — MIT
- [CTranslate2](https://github.com/OpenNMT/CTranslate2) — MIT
- [Codex CLI](https://github.com/openai/codex) — Apache-2.0
- [Claude Code](https://github.com/anthropics/claude-code) — Anthropic 이용약관 적용, 외부 CLI로만 연동
- FFmpeg — `ffprobe`는 설치된 외부 실행 파일을 쓰고, 오디오 디코딩용 라이브러리는 PyAV에
  동봉된 것을 씁니다(위 라이선스 참고).
