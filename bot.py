import os
import requests

from atproto import Client
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

TAG = "clouds"
TIMEZONE = ZoneInfo("America/Los_Angeles")

def to_utc_string(date):
    return (
        date.astimezone(timezone.utc)
        .isoformat(timespec="seconds")
        .replace("+00:00", "Z")
    )

def get_daily_posts(client):

    now = datetime.now(TIMEZONE)

    # midnight today and midnight yesterday
    end = now.replace(hour=0,minute=0,second=0,microsecond=0)
    start = end - timedelta(days=1)

    params = {
        "q": TAG,
        "tag": [TAG],
        "sort": "top",
        "since": to_utc_string(start),
        "until": to_utc_string(end),
        "limit": 100
    }

    response = client.app.bsky.feed.search_posts(params)

    return response.posts

def get_image_urls(post):
    urls = []
    embed = post.embed
    if embed and hasattr(embed,"images"):
        for image in embed.images:
            if image.fullsize:
                urls.append(image.fullsize)
    return urls

def get_best_post(posts):

    candidates = []

    for post in posts:
        images = get_image_urls(embed)
        if images:
            candidates.append((post, images))

    if not candidates:
        return None

    return max(
        candidates,
        key=lambda item: (
            item[0].get("like_count", 0),
            item[0].get("repost_count", 0),
            item[0].get("reply_count", 0)
        )
    )


def send_to_discord(post, images):

    webhook_url = os.environ.get("DISCORD_WEBHOOK_URL")

    if not webhook_url:
        raise RuntimeError("Where is the discord webhook url")

    author = post.author
    handle = author.handle

    rkey = post.uri.rsplit("/",1)[-1]
    post_url = f"https://bsky.app/profile/{handle}/post/{rkey}"

    text = post.record.text or ""

    likes = post.like_count or 0
    reposts = post.repost_count or 0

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
    print("loggin on to bsky")

    client = Client()

    client.login(
        os.environ["BLUESKY_HANDLE"],
        os.environ["BLUESKY_APP_PASSWORD"],
        fetch_bsky_profile=False
    )
    print("logged in")
    print("searching")
    posts = get_daily_posts(client)
    print(f"got {len(posts)} posts")
    result = get_best_post(posts)

    if result is None:
        print("No image posts found :c")
        return

    post, images = result

    print("selected post:")
    print(post.record.text)

    send_to_discord(post, images)

    print("posted on discord :3")


if __name__ == "__main__":
    main()
