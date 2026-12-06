import os
import requests
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

API_URL = "https://public.api.bsky.app/xrpc/app.bsky.feed.searchPosts"

TAG = "clouds"
TIMEZONE = ZoneInfo("America/Los_Angeles")

def to_utc_string(date):
    return (
        date.astimezone(timezone.utc)
        .isoformat(timespec="seconds")
        .replace("+00:00", "Z")
    )

def get_image_urls(value):
    urls = []

    if isinstance(value, dict):
        fullsize = value.get("fullsize")
        thumb = value.get("thumb")

        if isinstance(fullsize, str):
            urls.append(fullsize)
        elif isinstance(thumb, str):
            urls.append(thumb)

        for child in value.values():
            urls.extend(get_image_urls(child))

    elif isinstance(value, list):
        for child in value:
            urls.extend(get_image_urls(child))

    return list(dict.fromkeys(urls))

def get_daily_posts():

    now = datetime.now(TIMEZONE)

    # midnight today and midnight yesterday
    end = now.replace(hour=0, minute=0, second=0, microsecond=0)
    start = end - timedelta(days=1)

    params = {
        "q": TAG,
        "tag": TAG,
        "sort": "top",
        "since": to_utc_string(start),
        "until": to_utc_string(end),
        "limit": 100
    }

    response = requests.get(
        API_URL,
        params=params,
        timeout=30
    )

    response.raise_for_status()

    return response.json().get("posts", [])

def get_best_post(posts):

    candidates = []

    for post in posts:
        embed = post.get("embed", {})
        images = get_image_urls(embed)

        if images:
            candidates.append((post, images))

    if not candidates:
        return None

    return max(
        candidates,
        key=lambda item: (
            item[0].get("likeCount", 0),
            item[0].get("repostCount", 0),
            item[0].get("replyCount", 0)
        )
    )


def send_to_discord(post, images):

    webhook_url = os.environ.get("DISCORD_WEBHOOK_URL")

    if not webhook_url:
        raise RuntimeError("Missing Discord webhook URL.")

    author = post.get("author", {})
    handle = author.get("handle", "unknown")

    rkey = post["uri"].rsplit("/", 1)[-1]
    post_url = f"https://bsky.app/profile/{handle}/post/{rkey}"

    text = post.get("record", {}).get("text", "")

    likes = post.get("likeCount", 0)
    reposts = post.get("repostCount", 0)

    embed = {
        "title": f"Cool cloud - @{handle}",
        "url": post_url,
        "description": text[:4000] or "A cool picture of a cloud",
        "image": {
            "url": images[0]
        },
        "footer": {
            "text": f" {likes} likes | {reposts} reposts"
        }
    }

    response = requests.post(
        webhook_url,
        json={"embeds": [embed]},
        timeout=30
    )

    response.raise_for_status()


def main():
    print("Searching bsky")

    posts = get_daily_posts()
    print(f"Retrieved {len(posts)} posts.")

    result = get_best_post(posts)

    if result is None:
        print("No image posts found :c")
        return

    post, images = result

    print("Selected post:")
    print(post.get("record", {}).get("text", "(No text)"))

    send_to_discord(post, images)

    print("Posted on discord :3")


if __name__ == "__main__":
    main()
