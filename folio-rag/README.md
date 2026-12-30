# Folio 로컬 검색 실험실

프로젝트 루트에서 `./folio-rag/run.sh`를 실행하고 http://127.0.0.1:8765 에서 검색한다. 서버를 중지하려면 실행한 터미널에서 Ctrl+C를 누른다. 이미 실행 중이면 같은 포트로 두 번째 서버를 띄우지 않는다. 보고서는 서버 없이도 report.html로 열리며 새 질문은 서버가 필요하다.

## 실행 조건

이 Mac에서 Python 3.15, llama.cpp 1.2.0, Poppler, Tesseract 영어 데이터를 사용했다. Python 3.12 이상 표준 라이브러리, curl, pdftotext, pdfinfo, pdftoppm, tesseract, llama-embedding이 필요하다. 최초 실행만 [공식 GGUF](https://huggingface.co/Qwen/Qwen3-Embedding-4B-GGUF) 약 2.89 GB를 받아 고정 SHA-256을 대조한다. 추가 모델이나 API 키는 쓰지 않는다. 원문, 색인, 평가 문항을 외부에 전송하지 않는다.

```sh
cd folio-rag
python3 index.py
python3 previews.py
python3 evaluate.py
python3 search.py '캐시와 운영체제의 LRU 교체 대상은 각각 뭐야?' --scope CR
python3 search.py '어떤 것을 내보내지?' --page C50 --scope CR --mode V
python3 serve.py
```

C와 V는 컴퓨터구조 09-caches와 10-virtual-memory, P와 R은 운영체제 paging과 replace다. 범위는 파일 문자를 조합한다. 질문에 현재 페이지를 덧붙이는 --page 옵션은 CLI 전용이다. 웹의 복습 후보 영역은 전체 개인 자료함을 대상으로 하며 질문 검색 영역의 범위와 별개다. 답변 생성, 원문 권한 서비스, 선행 관계 자동 승인은 포함하지 않는다.

## 동작과 재현

- PDF 4개의 파일명과 과목은 index.py에 고정했다. 물리 1쪽을 한 대목으로 사용하고 반복 꼬리말을 제거한다. 본문 20자 미만이면 영어 OCR을 시도한다. 텍스트가 45자 미만인 쪽은 색인에 보존하되 검색에서 뺀다. 그림이나 수식의 의미를 시각적으로 해석하지 않는다.
- data/folio.sqlite에 파일 해시, 물리 쪽, 텍스트와 벡터를 저장한다. 같은 본문은 계산을 재사용하되 위치는 보존한다. Q5_K_M 마지막 토큰 2560차원 중 앞 768개를 L2 정규화한다. 파일 교체 시 다시 빌드한다. 단일 사용자용이며 운영 DB의 RLS, 장기 버전 보존, 삭제 정책을 구현하지 않는다. 예전 슬라이드 미리보기는 data/slides에 남을 수 있다. 보고서와 JSON에도 원문이 포함된다.
- A는 사전 + BM25, V는 코사인 전수 검색, B는 두 경로 각 20개를 RRF(k=60)로 결합한다. C와 D는 각각 B와 V를 바탕으로 일부 한국어 비교 문구를 감지해 과목별 1개씩 우선 확보하고, 한 과목이 없거나 최고 유사도가 0.45 미만일 때 보류한다. 단일 질문에도 같은 임계값을 적용한다. 임계값과 비교 규칙은 실험용이다. C는 일반적인 자연어 질문 분해를 구현하지 않는다. 복습 후보는 원문 벡터와 영어 용어로 같은 파일을 제외한 뒤 결합 순위 상위 20개 중 파일별 첫 후보를 최대 3개 표시한다.
- cases.tsv 열은 유형, 허용 파일, 정답 쪽, 질문이다. 쉼표는 대안, 슬래시는 둘 다 필요, 하이픈은 보류다. results.json과 report.html에 순위와 채점 결과가 저장된다. 시스템 개발 중 작성한 40개 점검 문항으로 독립 블라인드 평가가 아니다. 전체 자료 조건에서는 정답 있는 30개만 원래 정답 위치로 평가한다. 점수는 상위 5개 내 지정 쪽 포함 여부이며 지지 문장이나 실제 이해도를 평가하지 않는다.
- evaluate.py가 벡터 길이와 정규화, 결과 범위, 후보 파일 중복을 검사한다. 서버 실행 중 선택적으로 `uv run --no-project --python 3.13 --with playwright python smoke.py`로 Chrome 상호작용을 검증한다.
