# Folio 철학과 교재

Rebus Community의 영어 대학 교재 세 권을 PDF 원문 그대로 등록했다. 권별 저자와 기여자, 별도 이용 조건은 각 PDF의 저작권 면과 뒷부분에 있다. 공통 시리즈 편집자는 Christina Hendricks이며, 별도 표기가 없는 본문은 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)이다. 한글명은 자료함의 표시 이름이다.

| 교재와 원본 | 편집자 | PDF 쪽수 | Folio 문서 ID |
|---|---|---:|---|
| [인식론 · Introduction to Philosophy: Epistemology](https://press.rebus.community/intro-to-phil-epistemology/) | Brian C. Barnett | 195 | b214af907f591b37878f |
| [윤리학 · Introduction to Philosophy: Ethics](https://press.rebus.community/intro-to-phil-ethics/) | George Matthews | 118 | eac21ab05849a8d945a0 |
| [심리철학 · Introduction to Philosophy: Philosophy of Mind](https://press.rebus.community/intro-to-phil-of-mind/) | Heather Salazar | 99 | 6160c11d7f12e829c3f4 |

## 자료 활용

자료함에서 철학과 폴더를 열고 원하는 교재를 선택한다. Folio AI에서 철학 교재끼리 비교하려면 철학 교재를 열고 검색 범위를 해당 세 권으로 지정한다. 기존 컴퓨터공학 자료와 한국어 보고서도 보존했다. 본문의 자동 연결은 전체 자료함을 기준으로 계산된다.

| 한국어 질문 | 교재 세 권에서 의미 검색 1순위 |
|---|---|
| 게티어의 반례는 왜 정당화된 참인 믿음이 지식의 충분조건이 아님을 보여 주는가? | 인식론 PDF 34쪽 |
| 칸트의 정언명령은 무엇이며 보편화 원리는 어떻게 적용되는가? | 윤리학 PDF 71쪽 |
| 데카르트의 실체 이원론은 정신과 신체를 어떻게 구분하는가? | 심리철학 PDF 26쪽 |

## 확인 방법

프로젝트 루트에서 아래 명령을 실행한다. 등록된 PDF와 DB를 읽고 철학 교재 세 권으로 범위를 제한해 페이지 벡터, 개념 연결, 한국어 검색 예시를 검사한다. 결과 파일은 로컬의 `analysis.json`이다.

```sh
folio-prototype/.venv/bin/python philosophy/check.py
```

412쪽 중 9쪽에서 추출 가능한 텍스트가 없었다. Folio는 이런 쪽에 빈 페이지용 벡터를 저장하고 의미 검색에서 제외한다. 본문이 2,000자를 넘는 297쪽도 전체 추출 본문을 DB에 저장한다. 각 페이지의 의미 벡터는 앞 2,000자로 만든다. 위 결과는 질문 자체를 벡터화한 검색 예시다. 앱은 사용자가 읽는 쪽, 선택한 구절, 직전 대화와 질문 의도를 반영하므로 최종 인용 쪽은 달라질 수 있다.

## 개념 연결 분석

Folio가 추출한 용어 후보는 인식론 124개, 윤리학 102개, 심리철학 102개다. 같은 시리즈의 서문과 부록에는 다른 권의 목차, 저작권 안내 등 반복 문구가 많다. 세 권 전체를 대상으로 계산한 연결 중 출발과 도착이 모두 장 본문 범위에 있는 경우를 별도로 집계했다. 이 범위에는 장별 참고문헌도 포함된다.

| 집계 범위 | 고유 개념 ID | 방향별 연결 |
|---|---:|---:|
| 철학 교재 3권 전체 | 56 | 1,123 |
| 인식론 25~165쪽, 윤리학 23~104쪽, 심리철학 21~86쪽 사이 | 11 | 42 |

예를 들어 심리철학 77쪽에서 인식론 73쪽으로 자유의지(Free will), 인식론 156쪽에서 윤리학 90쪽으로 교차성(intersectionality)이 연결된다. 연결 건수는 방향별로 집계하며 개념의 의미가 정확히 일치하는지 별도로 판정하지 않았다. 위 필터는 분석에만 사용했고 Folio의 기존 연결 규칙과 원문은 유지했다.
