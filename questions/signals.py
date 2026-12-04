from django.db.models.signals import post_delete
from django.dispatch import receiver

from .models import Answer, AnswerLike, Question, QuestionLike
from .voting import adjust_rating


@receiver(post_delete, sender=QuestionLike)
def subtract_question_vote(sender, instance, using, **kwargs):
    adjust_rating(Question, instance.question_id, -instance.value, using=using)


@receiver(post_delete, sender=AnswerLike)
def subtract_answer_vote(sender, instance, using, **kwargs):
    adjust_rating(Answer, instance.answer_id, -instance.value, using=using)
