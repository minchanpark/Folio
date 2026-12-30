# Folio · 로컬 학습 공간

`folio-prototype`에서 `./start.sh`를 실행하고 [Folio](http://127.0.0.1:5173)를 연다. 이미 실행 중이면 새로고침한다. 서버를 실행한 터미널에서 Ctrl+C를 누르면 모델 프로세스도 종료된다.

## 시작하기

1. 자료가 없으면 **첫 PDF를 추가하세요**에서 시작한다. 새 문서는 1쪽부터 열리며 읽던 문서는 같은 브라우저에서 마지막 위치로 돌아간다.
2. **PDF 추가**로 로컬 파일을 등록한다. 하나의 PDF는 50MB 이하, 1~500쪽까지 지원한다. 등록이 끝나면 다른 자료와 공유하는 개념과 대표 쪽을 볼 수 있다.
3. 본문에 밑줄이 표시된 표현을 누르거나 **연결** 탭에서 개념을 고른다. 공통 개념이 없으면 문맥이 비슷한 자료를 별도로 표시한다. 연결은 자료함 전체를 기준으로 계산한다.
4. **나란히 보기**에서 공통 개념 위에 마우스를 올리면 두 구절이 연결된다. 누르면 선을 고정한다. 두 구절이 화면 안에 있을 때 선이 나타난다. 스캔 자료에 텍스트 레이어가 없거나 글자 위치를 확인할 수 없으면 밑줄과 선이 생략된다.
5. 본문을 드래그해 **질문**을 누르면 선택한 구절이 입력창에 붙는다. **쉽게 설명**은 즉시 요청을 보낸다. **Folio AI**의 검색 범위는 입력창에서 선택한다. 현재 쪽과 비교 중인 쪽은 항상 포함된다.
6. 답변의 출처에서 원문을 열 수 있다. **검색 과정**에 해석한 질문, 후보, 처리 시간과 비교 시 인용문 관계 추정이 표시된다. 검색은 ⌘K, 북마크는 ⌘D, 페이지 이동은 좌우 화살표를 사용한다.

## 실행 환경과 데이터

- Node 24, npm, uv, Python 3.13, Poppler, 한국어와 영어 Tesseract, llama.cpp의 llama-server와 llama-embedding을 사용한다. 최초 의존성 설치에 네트워크가 필요하다.
- 모델 경로는 `../folio-rag/data/Qwen3-Embedding-4B-Q5_K_M.gguf`와 `../question-lab/data/Qwen3.5-4B-Q4_K_M.gguf`다. 이전 실험의 평가표나 정답은 실행 과정에서 읽지 않는다.
- 서버가 시작되면 `../sources`와 `data/uploads`의 PDF를 확인한다. 해당 디렉터리에 기존 강의 PDF가 없어도 실행할 수 있다. 화면에서 추가한 파일은 `data/uploads`에 복사한다. 대화, 평가, 개념 후보와 임베딩은 `data/folio.db`에 저장한다. 탭·북마크·노트는 브라우저 localStorage에 남는다.
- 실행은 단일 사용자용이다. 로컬 서버는 127.0.0.1에 바인딩한다. 신뢰하는 PDF만 등록한다. 본문 검색어는 접근 로그에 남을 수 있다.
- 개발 중 화면 변경은 `npm run build` 후 새로고침하고 백엔드 변경은 재시작한다.

## 검색과 연결

- `backend/library.py`는 본문과 반복되는 쪽 번호 꼬리말을 분리하고 텍스트가 부족한 페이지에 OCR을 시도한다. 페이지 첫 2,000자를 임베딩하고 768차원으로 정규화한다. 문서 식별에는 내용 해시를 사용하므로 프로젝트를 옮겨도 같은 파일의 기록을 유지할 수 있다.
- `backend/discovery.py`는 각 문서를 여러 구간으로 나눠 로컬 모델에 주요 용어와 동의어 후보를 요청한다. 원문에 있는 용어만 채택하고 표지에 있는 과목명만 사용한다. 나머지는 미분류로 둔다. 첫 색인에는 추론 시간이 걸리며 이후에는 문서 해시와 처리 버전에 맞는 결과를 재사용한다. 모델 추출이 실패하면 명시된 약어·표제 등으로 동작하며 다음 시작 때 재시도한다.
- `backend/concepts.py`는 선택한 문서 범위에서만 용어를 모은다. 괄호 안의 약어·풀이와 한영 병기, 모델이 서로 대응하는 것으로 제안했고 실제 원문에도 있는 표현을 이용한다. 다른 뜻의 약어와 문맥이 약한 단일어는 보수적으로 처리한다. 제목, 빈도와 문맥 유사도로 파일별 대표 쪽을 고른다. 정규화와 약어 인식에는 언어별 규칙이 남아 있다.
- `backend/engine.py`는 질문·선택·현재 페이지·이전 대화를 해석해 검색 범위를 판단한다. 검색이 필요하면 원 질문과 자료의 언어에 맞춘 검색어로 후보를 찾고 로컬 모델로 재정렬한다. 비교할 때 자료별 근거를 따로 추출하고 양쪽을 종합한다. 원문과 일치하는 인용문 두 개가 있을 때만 관계를 추정한다. 이 추정은 검색 과정에 표시하며 자료함의 연결을 확정하거나 저장하는 데 쓰지 않는다.

## 검증

[검증 결과와 한계](VALIDATION.md)를 참고한다. 아래 검사는 `folio-prototype`에서 실행한다. 합성 검사는 별도의 임시 라이브러리와 로컬 모델 프로세스를 사용한다. 실험별 결과 JSON은 data에 저장한다.

```sh
npm test
.venv/bin/python -m unittest backend.test_concepts backend.test_engine
.venv/bin/python -m backend.check_links
.venv/bin/python -m tests.generalization
.venv/bin/python -m tests.relations
```

다음 회귀 검사는 로컬 서버가 실행된 상태에서 순서대로 수행한다. 일부는 별도로 준비한 강의 PDF가 필요하다. 내부 보고서용 검사는 로컬에 전용 테스트 파일이 있을 때만 실행한다. 브라우저 검사는 Chrome을 사용한다. 검사에서 만든 임시 파일과 대화만 정리한다.

```sh
.venv/bin/python tests/upload.py
.venv/bin/python tests/links.py
.venv/bin/python backend/smoke.py
if [ -f tests/report_qa.py ]; then .venv/bin/python -m tests.report_qa; fi
uv run --no-project --python 3.13 --with playwright python tests/links_ui.py
uv run --no-project --python 3.13 --with playwright python tests/ui.py
```
