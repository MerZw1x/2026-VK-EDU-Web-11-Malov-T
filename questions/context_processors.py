from django.db.models import Max
from django.utils import timezone
from django.core.cache import cache

from .models import Answer, Question, Tag
from datetime import timedelta

POPULAR_TAGS_KEY = "popular_tags"
BEST_MEMBERS_KEY = "best_members"

def get_popular_tags():
    tags = cache.get(POPULAR_TAGS_KEY)
    if tags is not None:
        return tags

    tags = Tag.objects.popular()[:10]
    cache.set(POPULAR_TAGS_KEY, tags, 1200)
    return tags

def get_best_members():
    members = cache.get(BEST_MEMBERS_KEY)
    if members is not None:
        return members

    members = calculate_best_members()
    cache.set(BEST_MEMBERS_KEY, members, 1200)
    return members

def calculate_best_members():
    since = timezone.now() - timedelta(days=7)
    candidates = []

    for model in (Question, Answer):
        candidates.extend(
            model.objects.filter(created_at__gte=since, author__isnull=False)
            .values("author_id", "author__username")
            .annotate(score=Max("rating"))
            .order_by("-score", "author_id")[:10]
        )

    candidates.sort(key=lambda member: (-member["score"], member["author_id"]))

    members = {}
    for member in candidates:
        members.setdefault(member["author_id"], member)

    return list(members.values())[:10]


def sidebar(request):
    return {
        "popular_tags": get_popular_tags(),
        "best_members": get_best_members()}
