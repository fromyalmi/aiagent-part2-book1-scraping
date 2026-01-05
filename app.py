import requests
from bs4 import BeautifulSoup
import pandas as pd
import time
import json
from urllib.parse import urljoin
from pathlib import Path

# ==========================================
# 설정값 (초보자용: 여기만 조절하면 됨)
# ==========================================
BASE_URL = "https://books.toscrape.com/"
DETAIL_LIMIT = 10        # 교안: 상세는 상위 10권만
SLEEP_SEC = 1            # 서버 매너 휴식
TIMEOUT_SEC = 20
OUTPUT_DIR = Path("output")

CSV_NAME = "books_scraping.csv"
JSONL_NAME = "books_scraping_llm.jsonl"
FAILED_NAME = "failed_urls.txt"


# ==========================================
# 상세 페이지 파싱 함수
# ==========================================
def parse_detail(session: requests.Session, url: str) -> dict:
    """
    상세 페이지에서 카테고리, 설명, UPC, 리뷰 수를 가져옵니다.
    실패하면 예외를 던집니다(상위에서 실패 기록하고 기본값 채움).
    """
    r = session.get(url, timeout=TIMEOUT_SEC)
    r.raise_for_status()
    s = BeautifulSoup(r.text, "html.parser")

    # 카테고리
    breadcrumb = s.select("ul.breadcrumb li a")
    category = breadcrumb[-1].get_text(strip=True) if breadcrumb else "N/A"

    # 설명
    description = ""
    desc_header = s.select_one("#product_description")
    if desc_header:
        p = desc_header.find_next_sibling("p")
        description = p.get_text(" ", strip=True) if p else ""

    # 상품 정보 테이블
    info = {}
    for row in s.select("table.table.table-striped tr"):
        th = row.select_one("th")
        td = row.select_one("td")
        if not th or not td:
            continue
        key = th.get_text(strip=True)
        value = td.get_text(strip=True)
        info[key] = value

    return {
        "category": category,
        "description": description,
        "upc": info.get("UPC"),
        "num_reviews": info.get("Number of reviews"),
    }


def to_llm_record(row_: pd.Series) -> dict:
    """LLM 입력용 JSONL(한 줄 = 한 책) 포맷"""
    return {
        "source": "books.toscrape.com",
        "title": row_.get("title"),
        "category": row_.get("category"),
        "price": row_.get("price"),
        "rating": row_.get("rating"),
        "availability": row_.get("availability"),
        "num_reviews": row_.get("num_reviews"),
        "description": row_.get("description"),
    }


def main():
    print("🚀 수집 작전을 시작합니다... (교안 정합성: 20권 목록 → 상위 10권 상세 → 10권 저장)")

    # output 폴더 생성
    OUTPUT_DIR.mkdir(exist_ok=True)

    # requests를 Session으로 쓰면 조금 더 안정적/효율적
    session = requests.Session()
    session.headers.update({
        "User-Agent": "Mozilla/5.0 (compatible; beginner-scraper/1.0)"
    })

    # ==========================================
    # 1) 목록 페이지 수집 (20권)
    # ==========================================
    resp = session.get(BASE_URL, timeout=TIMEOUT_SEC)
    resp.raise_for_status()

    soup = BeautifulSoup(resp.text, "html.parser")
    items = soup.select("article.product_pod")
    print(f"📦 목록에서 {len(items)}권 발견 (기대: 20)")

    rows = []
    for item in items:
        a_tag = item.select_one("h3 a")
        if not a_tag:
            continue

        title = a_tag.get("title", "").strip()
        rel_url = a_tag.get("href", "")

        # ✅ 핵심: urljoin으로 상세 URL 안전 결합 (catalogue 중복 방지)
        detail_url = urljoin(BASE_URL, rel_url)

        price_tag = item.select_one("p.price_color")
        price = price_tag.get_text(strip=True) if price_tag else ""

        availability_tag = item.select_one("p.instock.availability")
        availability = availability_tag.get_text(" ", strip=True) if availability_tag else ""

        rating_tag = item.select_one("p.star-rating")
        rating = ""
        if rating_tag and rating_tag.has_attr("class") and len(rating_tag["class"]) > 1:
            rating = rating_tag["class"][1]  # One~Five

        rows.append({
            "title": title,
            "price": price,
            "availability": availability,
            "rating": rating,
            "detail_url": detail_url
        })

    # “말말증명”: 실제로 20권을 뽑았는지 1차 검증
    if len(rows) != 20:
        print(f"⚠️ 경고: rows가 20이 아닙니다. 현재 {len(rows)}권입니다. (사이트 구조 변화 가능)")

    # ==========================================
    # 2) 상세 데이터 병합 (상위 10권만)
    # ==========================================
    print(f"🔍 상위 {DETAIL_LIMIT}권 상세 병합 시작...")

    enriched_rows = []
    failed_logs = []  # 실패 기록 저장

    for i, row in enumerate(rows[:DETAIL_LIMIT]):
        try:
            detail = parse_detail(session, row["detail_url"])
            row.update(detail)
        except Exception as e:
            # 실패는 숨기지 않고 기록 + 기본값 채워서 정합성(10권) 유지
            failed_logs.append(f"{row.get('title','(no title)')} | {row.get('detail_url')} | {repr(e)}")
            row.update({
                "category": "N/A",
                "description": "",
                "upc": None,
                "num_reviews": None,
            })

        enriched_rows.append(row)
        time.sleep(SLEEP_SEC)

        print(f"   [{i+1}/{DETAIL_LIMIT}] {row['title'][:30]}... 완료")

    # ==========================================
    # 3) DataFrame 만들기 + 정제 (저장 대상은 10권만!)
    # ==========================================
    df = pd.DataFrame(enriched_rows)

    # 숫자 변환
    df["num_reviews"] = pd.to_numeric(df["num_reviews"], errors="coerce")
    # 결측치 정리
    df["description"] = df["description"].fillna("")
    df["category"] = df["category"].fillna("N/A")

    print("✨ 데이터 정제 완료!")
    print(f"✅ 최종 저장 대상: {len(df)}권 (기대: 10)")

    # ==========================================
    # 4) CSV 저장 (검증용)
    # ==========================================
    csv_path = OUTPUT_DIR / CSV_NAME
    df.to_csv(csv_path, index=False, encoding="utf-8-sig")
    print(f"🧾 CSV 저장 완료: {csv_path.resolve()}")

    # ==========================================
    # 5) JSONL 저장 (LLM 입력용) - 10줄만 저장
    # ==========================================
    jsonl_path = OUTPUT_DIR / JSONL_NAME
    with open(jsonl_path, "w", encoding="utf-8") as f:
        for _, r in df.iterrows():
            f.write(json.dumps(to_llm_record(r), ensure_ascii=False) + "\n")

    print(f"📦 JSONL 저장 완료: {jsonl_path.resolve()} (기대: 10줄)")

    # ==========================================
    # 6) 실패 URL 저장 (추적용)
    # ==========================================
    failed_path = OUTPUT_DIR / FAILED_NAME
    if failed_logs:
        with open(failed_path, "w", encoding="utf-8") as f:
            f.write("\n".join(failed_logs))
        print(f"⚠️ 상세 실패 {len(failed_logs)}건 기록: {failed_path.resolve()}")
    else:
        # 실패 없으면 파일을 비우거나 만들지 않아도 되는데, “있으면 찾기 쉽게” 빈 파일 생성
        with open(failed_path, "w", encoding="utf-8") as f:
            f.write("")
        print("✅ 상세 실패 0건 (failed_urls.txt는 빈 파일로 생성)")

    # ==========================================
    # 7) 최종 검증 출력
    # ==========================================
    print("\n🔎 검증 요약")
    print(f"- 목록 수집: {len(rows)}권")
    print(f"- 상세 병합/저장 대상: {len(df)}권")
    print(f"- JSONL 파일 경로: {jsonl_path.resolve()}")
    print(f"- CSV 파일 경로: {csv_path.resolve()}")
    print("✅ 끝!")


if __name__ == "__main__":
    main()
