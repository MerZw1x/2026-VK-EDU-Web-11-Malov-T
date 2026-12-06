from django.core.mail import send_mail
from django.core.cache import cache
from django.conf import settings

from cent import Client

from .context_processors import POPULAR_TAGS_KEY, BEST_MEMBERS_KEY, calculate_best_members
from .models import Answer, Tag
from application.celery import app


@app.task(bind=True, ignore_result=True)
def debug_task(self):
    print(f'Request: {self.request!r}')

@app.task(ignore_result=True)
def send_answer_to_cent(answer_id):
    answer = Answer.objects.filter(id=answer_id).select_related("author").first()
    if not answer:
        return None

    client = Client(settings.CENTRIFUGO_API_URL, api_key=settings.CENTRIFUGO_API_KEY)
    result = client.publish(channel=f"questions:{answer.question_id}", data=answer.as_json())

@app.task(ignore_result=True)
def refresh_popular_tags_cache():
    tags = Tag.objects.popular()[:10]
    cache.set(POPULAR_TAGS_KEY, tags, 1200)

@app.task(ignore_result=True)
def refresh_best_members_cache():
    members = calculate_best_members()
    cache.set(BEST_MEMBERS_KEY, members, 1200)

@app.task(ignore_result=True)
def send_answer_to_mail(answer_id):
    answer = Answer.objects.filter(id=answer_id).select_related("author").first()
    if not answer or answer.author.id == answer.question.author.id: 
        return None

    send_mail(
        "Новые ответы",
        f"Появился новый ответ на вопрос '{answer.question.title}': \n\n{answer.text}",
        "test@example.com",
        [answer.question.author.email],
    )
    
