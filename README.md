# Folio

Folio는 PDF를 읽으며 여러 문서에 등장하는 개념을 연결하고, 선택한 구절에 대해 질문할 수 있는 로컬 학습 도구입니다. 두 문서를 나란히 놓고 답변에 인용된 페이지로 이동할 수 있습니다.

## 로컬 실행

Node.js 24와 npm, Python 3.13, uv, Poppler, 한국어·영어 데이터를 갖춘 Tesseract, llama.cpp의 `llama-server`와 `llama-embedding`이 필요합니다.

저장소 루트에서 다음 명령을 실행하세요. 처음 두 명령은 고정된 버전의 임베딩 모델과 생성 모델을 다운로드하고 SHA-256 체크섬을 확인합니다. 모델 두 개에 약 5.3 GiB의 디스크 공간이 필요합니다.

```sh
python3 folio-rag/model.py
python3 question-lab/models.py
cd folio-prototype
./start.sh
```

[Folio 열기](http://127.0.0.1:5173)에서 **PDF 추가**로 신뢰하는 자료를 등록하세요. 첫 색인에는 시간이 걸릴 수 있습니다. 종료할 때는 서버 터미널에서 Ctrl+C를 누르세요.

## 프로젝트 구성

| 경로 | 내용 |
| --- | --- |
| [folio-prototype](folio-prototype/README.md) | React PDF 뷰어, FastAPI 서버, 개념 연결과 질의응답 |
| [folio-rag](folio-rag/README.md) | 페이지 단위 검색 실험 |
| [question-lab](question-lab/README.md) | 질문 의도 해석과 근거 재정렬 실험 |
| [philosophy](philosophy/README.md) | 철학 교재 출처와 분야별 검색 점검 |

## 데이터와 테스트

PDF 원본, SQLite DB, 모델 가중치, 대화와 실행 결과는 로컬에 저장됩니다. 새로 복제한 프로젝트는 빈 자료함으로 시작합니다. 개별 실험을 재현하려면 각 디렉터리의 README에 명시된 PDF를 별도로 준비하세요.

프론트엔드를 빌드하면 서버가 읽는 정적 파일도 생성됩니다. 최초 실행으로 의존성을 설치한 뒤 `folio-prototype`에서 다음 검사를 실행할 수 있습니다.

```sh
npm run build
.venv/bin/python -m unittest backend.test_concepts backend.test_engine
```
