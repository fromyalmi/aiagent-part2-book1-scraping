# Books to Scrape - Scraping Practice (KOR/ENG)

(KOR) 이 프로젝트는 books.toscrape.com 사이트에서 도서 목록을 수집하고, **상위 10권만 상세 페이지 데이터를 추가로 수집**한 뒤 CSV/JSONL로 저장합니다.  
(강의 교안 흐름: "목록(약 20권) -> 상위 10권 상세 병합 -> 저장")

(ENG) This project scrapes books from books.toscrape.com, enriches **top 10 books only** via detail pages, and exports CSV/JSONL.

Target site: https://books.toscrape.com/

---

## What this script does / 스크립트가 하는 일

### 한국어(KOR)
- 메인 목록 페이지에서 도서 목록을 수집합니다 (보통 약 20권).
- 각 도서의 상세 URL을 안전하게 생성합니다.
- **상위 10권만** 상세 페이지에 접속해 다음 정보를 추가 수집합니다:
  - category (카테고리)
  - description (설명)
  - upc
  - number of reviews (리뷰 수)
- pandas로 데이터 정리(숫자 변환, 결측치 처리)를 수행합니다.
- 결과를 `output/` 폴더에 저장합니다:
  - `books_scraping.csv` (검증/확인용 CSV, 상위 10권)
  - `books_scraping_llm.jsonl` (LLM 입력용 JSONL, 상위 10권 = 10줄)
  - `failed_urls.txt` (상세 페이지 실패 로그)

### English(ENG)
- Collects books from the main list page (usually ~20).
- Builds safe detail-page URLs.
- Fetches detail data for **top 10 only**:
  - category, description, upc, number of reviews
- Cleans data with pandas (type conversion, missing values).
- Exports to `output/`:
  - `books_scraping.csv`
  - `books_scraping_llm.jsonl` (10 lines total)
  - `failed_urls.txt`

---

## Setup & Run (Windows CMD) / 설치 및 실행

### 1) (권장) 가상환경 생성/활성화
```bat
python -m venv .venv
.venv\Scripts\activate
```

### 2) 라이브러리 설치
```bat
python -m pip install -U pip
python -m pip install -r requirements.txt
```

### 3) 실행
```bat
python app.py
```

---

## Quick verification / 빠른 검증

(KOR) JSONL 파일은 **10줄**이어야 합니다.  
(ENG) JSONL should contain **10 lines**.

```bat
find /c /v "" output\books_scraping_llm.jsonl
```

Expected output / 기대값: 10

---

## Notes / 참고

(KOR)
- JSONL은 "한 줄 = 한 권" 구조라서 LLM 입력에 적합합니다.
- 상세 페이지 404가 나면 URL 조합 문제가 흔한데, 이 프로젝트는 URL 중복 경로 문제를 피하도록 구성되어 있습니다.
- CSV가 에디터에서 이상하게 보이면 UTF-8로 다시 열어보세요.

(ENG)
- JSONL is one-record-per-line (LLM-friendly).
- Detail-page 404 errors are often URL-join issues; this project avoids duplicated paths.
- If CSV looks weird due to encoding, reopen with UTF-8.

---

## Folder structure
scraping_practice/
├─ app.py
├─ requirements.txt
├─ .gitignore
└─ output/
   ├─ books_scraping.csv
   ├─ books_scraping_llm.jsonl
   └─ failed_urls.txt

