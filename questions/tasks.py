from application.celery import app

@app.task(bind=True, ignore_result=True)
def debug_task(self):
    print(f'Request: {self.request!r}')


from cent import Client
from django.conf import settings

from questions.models import Answer
@app.task(ignore_result=True)
def send_answer_to_cent(answer_id):
    answer = Answer.objects.filter(id=answer_id).select_related("author").first()
    if not answer:
        return None

    client = Client(settings.CENTRIFUGO_API_URL, api_key=settings.CENTRIFUGO_API_KEY)
    result = client.publish(channel=f"questions:{answer.question_id}", data=answer.as_json())

import requests
from django.core.cache import cache

@app.task(ignore_result=True)
def refresh_cache():
    response = requests.get('https://api.api-ninjas.com/v1/jokes', headers={'X-API-KEY': settings.JOKE_API_KEY})
    data = response.json()
    joke = data[0]['joke']
    cache.set('joke', joke, 60)


from django.core.mail import send_mail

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
    
