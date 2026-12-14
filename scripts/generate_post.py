"""주제 목록에서 하나를 골라 Claude로 블로그 초안을 쓰고 _posts/ 에 저장한다."""
import os, sys, json, datetime, pathlib, urllib.request, urllib.error

ROOT = pathlib.Path(__file__).resolve().parent.parent
MODEL = os.environ.get("CLAUDE_MODEL", "claude-sonnet-5-5")
KST = datetime.timezone(datetime.timedelta(hours=9))
now = datetime.datetime.now(KST)


def read_lines(name):
    p = ROOT / name
    if not p.exists():
        return []
    return [l.strip() for l in p.read_text(encoding="utf-8").splitlines()
            if l.strip() and not l.strip().startswith("#")]


topics = read_lines("topics.txt")
used = set(read_lines("used_topics.txt"))
remaining = [t for t in topics if t not in used]
if not remaining:
    print("남은 주제가 없습니다. topics.txt에 주제를 추가해 주세요.")
    sys.exit(0)
topic = remaining[0]

SYSTEM = """당신은 농업 정보를 쉽게 풀어 쓰는 블로그 작가입니다.
독자는 50대 전후의 농업인과 일반 독자입니다. 아래 규칙을 지키세요.

[말투]
- 정중하고 따뜻한 존댓말(~합니다, ~하세요)로 씁니다.
- 한 문장은 짧게, 한 문단은 2~3문장으로 씁니다.
- 어려운 한자어·영어는 피하고, 꼭 필요하면 괄호로 쉬운 설명을 붙입니다.
- 과장, 광고 문구, 이모지는 쓰지 않습니다.

[구성]
- 첫 줄은 반드시 "제목: (제목)" 형식으로 씁니다. 제목은 25자 안팎으로 구체적으로 씁니다.
- 한 줄 비운 뒤 본문을 마크다운으로 씁니다.
- 본문은 "## 소제목" 3~4개로 나누고, 순서가 있는 작업은 1. 2. 3. 번호로 씁니다.
- 마지막에 "## 오늘의 한 줄" 소제목으로 핵심을 한 문장 정리합니다.
- 분량은 공백 포함 1,500~2,200자입니다.

[정확성]
- 필요하면 웹 검색으로 최신 정보를 확인합니다.
- 금액, 날짜, 신청 기간, 법령, 농약 사용 기준처럼 틀리면 곤란한 내용은 근거가 확실할 때만 씁니다.
- 확실하지 않은 내용은 문장 끝에 "(확인 필요)"를 붙입니다.
- 지역·해마다 달라지는 내용은 "가까운 농업기술센터나 면사무소에 확인하세요"라고 안내합니다.
- 농약·비료는 반드시 제품 라벨의 사용법을 따르라고 안내합니다."""

USER = f"""오늘은 {now.year}년 {now.month}월 {now.day}일입니다. 지금 계절에 맞게 써 주세요.
주제: {topic}"""

body = {
    "model": MODEL,
    "max_tokens": 4000,
    "system": SYSTEM,
    "messages": [{"role": "user", "content": USER}],
    "tools": [{"type": "web_search_20250305", "name": "web_search", "max_uses": 3}],
}
req = urllib.request.Request(
    "https://api.anthropic.com/v1/messages",
    data=json.dumps(body).encode("utf-8"),
    headers={
        "x-api-key": os.environ["ANTHROPIC_API_KEY"],
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
    },
)
try:
    with urllib.request.urlopen(req, timeout=300) as r:
        data = json.load(r)
except urllib.error.HTTPError as e:
    print("API 오류:", e.code, e.read().decode("utf-8", "replace"))
    sys.exit(1)

text = "".join(b.get("text", "") for b in data["content"] if b.get("type") == "text").strip()
title, content = topic, text
for i, line in enumerate(text.splitlines()):
    if line.strip().startswith("제목:"):
        title = line.split(":", 1)[1].strip().strip('"“”')
        content = "\n".join(text.splitlines()[i + 1:]).strip()
        break
if len(content) < 500:
    print("글이 너무 짧아 중단합니다:\n", text)
    sys.exit(1)

day = now.strftime("%Y-%m-%d")
n = len(list((ROOT / "_posts").glob(f"{day}-*.md"))) + 1
path = ROOT / "_posts" / f"{day}-{n}.md"
path.write_text(
    "---\nlayout: post\n"
    f"title: {json.dumps(title, ensure_ascii=False)}\n"
    f"date: {now.strftime('%Y-%m-%d %H:%M:%S +0900')}\n"
    f"topic: {json.dumps(topic, ensure_ascii=False)}\n---\n\n{content}\n",
    encoding="utf-8",
)
with open(ROOT / "used_topics.txt", "a", encoding="utf-8") as f:
    f.write(topic + "\n")

out = os.environ.get("GITHUB_OUTPUT")
if out:
    with open(out, "a", encoding="utf-8") as f:
        f.write(f"title={title}\n")
print("작성 완료:", path.name, "|", title)
