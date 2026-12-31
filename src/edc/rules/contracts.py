import re


def decouper_par_article(text: str) -> dict[str, str]:
    parties = re.split(r"(?m)^\s*Article\s+(\d+)\.\s*", text)
    articles = {}
    for i in range(1, len(parties), 2):
        num = parties[i]
        contenu = parties[i + 1].strip()
        if num in articles:
            raise ValueError(f"Article {num} présent en double.")
        articles[num] = contenu
    return articles
