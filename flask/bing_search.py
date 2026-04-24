from flask import Flask, request, jsonify
import requests
from bs4 import BeautifulSoup

app = Flask(__name__)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/122.0.0.0 Safari/537.36"
    )
}


def search_bing(query: str, num_results: int = 5) -> list[dict]:
    url = f"https://www.bing.com/search?q={requests.utils.quote(query)}"
    response = requests.get(url, headers=HEADERS, timeout=10)
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")
    results = []

    for li in soup.select("li.b_algo")[:num_results]:
        title_tag = li.select_one("h2 a")
        snippet_tag = li.select_one(".b_caption p")

        title = title_tag.get_text(strip=True) if title_tag else "No title"
        link = title_tag["href"] if title_tag and title_tag.has_attr("href") else "#"
        snippet = snippet_tag.get_text(strip=True) if snippet_tag else "No description"

        results.append({"title": title, "link": link, "snippet": snippet})

    return results


@app.route("/search", methods=["GET"])
def search():
    query = request.args.get("q", "").strip()
    if not query:
        return jsonify({"error": "Please provide a query using ?q=your+question"}), 400

    results = search_bing(query)
    return jsonify({"query": query, "results": results})


if __name__ == "__main__":
    app.run(debug=True)
